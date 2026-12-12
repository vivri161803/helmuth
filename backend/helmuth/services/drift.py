from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import (
    boards,
    decisions,
    events,
    labeled_examples,
    realign_previews,
    tenants,
    tiles,
)
from helmuth.domain.models import (
    BoardStep,
    Decision,
    DecisionMoved,
    DecisionState,
    Fact,
    RealignmentStale,
    Relation,
    TransitionReviewed,
)
from helmuth.jobs import queue
from helmuth.models import budget, embeddings
from helmuth.models.llm import ModelUnavailable, synchronous_calls
from helmuth.pipeline import classify, extraction, first_contact, retrieval
from helmuth.services import source_links


class PendingEvidence(BaseModel):
    source: str
    ref: str
    url: str | None = None
    excerpt: str = ""
    nli: str
    committed: bool
    occurred_at: datetime


class PendingTransition(BaseModel):
    transition_id: UUID
    decision_id: UUID
    statement: str
    from_state: DecisionState | None
    to_state: DecisionState
    relation: Relation
    new_statement: str | None = None
    new_tile_id: UUID | None = None
    pending_tile_id: UUID | None = None
    evidence: list[PendingEvidence] = Field(default_factory=list)
    confidence: float
    last_seq: int
    board_url: str | None = None


@dataclass(frozen=True)
class Correction:
    state: DecisionState | None
    statement: str
    tile_id: UUID | None


def _board_page_url(
    site_url: str | None,
    jira_project_key: str | None,
    app_id: str | None,
    environment_id: str | None,
) -> str | None:
    if not (site_url and jira_project_key and app_id and environment_id):
        return None
    base = site_url.rstrip("/")
    return (
        f"{base}/jira/software/projects/{jira_project_key}"
        f"/apps/{app_id}/{environment_id.rsplit('/', 1)[-1]}"
    )


def _board_url(
    site_url: str | None,
    jira_project_key: str | None,
    app_id: str | None,
    environment_id: str | None,
    decision_id: UUID,
) -> str | None:
    page = _board_page_url(site_url, jira_project_key, app_id, environment_id)
    return f"{page}?decision={decision_id}" if page else None


async def board_url_for(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, decision_id: UUID
) -> str | None:
    site_url, project_key, app_id, environment_id = await _url_context(conn, tenant_id, board_id)
    return _board_url(site_url, project_key, app_id, environment_id, decision_id)


async def _url_context(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID
) -> tuple[str | None, str | None, str | None, str | None]:
    board_project_key = (
        await conn.execute(
            select(boards.c.jira_project_key).where(
                boards.c.id == board_id,
                boards.c.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    tenant_row = (
        (
            await conn.execute(
                select(tenants.c.site_url, tenants.c.app_id, tenants.c.environment_id).where(
                    tenants.c.id == tenant_id
                )
            )
        )
        .mappings()
        .first()
    )
    return (
        tenant_row["site_url"] if tenant_row else None,
        board_project_key,
        tenant_row["app_id"] if tenant_row else None,
        tenant_row["environment_id"] if tenant_row else None,
    )


def _summarize_fact(event_type: str, payload: dict[str, Any], tile_titles: dict[str, str]) -> str:
    if event_type == "decision_created":
        decision_data = payload.get("decision")
        if isinstance(decision_data, dict) and decision_data.get("origin") == "emerged":
            return "New decision emerged from project activity."
        return "Decision created from the specification."
    if event_type == "decision_moved":
        to_tile = payload.get("to_tile")
        target = tile_titles.get(str(to_tile), "another tile") if to_tile else "Other"
        if payload.get("manual"):
            return f"Moved to {target} by a person."
        return f"Moved to {target}."
    if event_type == "transition_proposed":
        return f"Proposed transition to {payload.get('to_state', 'unknown')}."
    if event_type == "evidence_added":
        return "New evidence added to the open transition."
    if event_type == "transition_reviewed":
        if payload.get("outcome") == "corrected":
            return "Transition corrected by a person."
        return "Transition confirmed."
    if event_type == "first_contact":
        return "First contact with code recorded."
    if event_type == "baseline_updated":
        return "The specification text of the decision was updated."
    if event_type == "realignment_previewed":
        return f"Previewed the action {_realign_label(payload)}."
    if event_type == "realignment_executed":
        return _summarize_realignment(payload)
    if event_type == "realignment_stale":
        target = f" ({payload['external_ref']})" if payload.get("external_ref") else ""
        return (
            f"The transition was reviewed again after the action {_realign_label(payload)}"
            f"{target}: the action was taken on a verdict that was later corrected, "
            "check it by hand."
        )
    return f"{event_type.replace('_', ' ').capitalize()}."


REALIGN_LABELS = {
    "accept": "Accept",
    "open_ticket": "Open ticket",
    "update_spec": "Update the spec",
}
REALIGN_SOURCES = {"open_ticket": "jira", "update_spec": "confluence"}


def _realign_label(payload: Mapping[str, Any]) -> str:
    kind = str(payload.get("kind") or "")
    return REALIGN_LABELS.get(kind, kind.replace("_", " "))


def _summarize_realignment(payload: Mapping[str, Any]) -> str:
    kind = payload.get("kind")
    if kind == "accept":
        return f"Accepted the current version: {payload.get('reason') or ''}".rstrip()
    if kind == "open_ticket":
        return f"Opened ticket {payload.get('external_ref')} to realign the specification."
    return f"Updated the specification page {payload.get('external_ref')}."


def _realignment_evidence(
    event_type: str, payload: Mapping[str, Any], occurred_at: datetime
) -> list[dict[str, Any]]:
    if event_type not in ("realignment_executed", "realignment_stale"):
        return []
    if not payload.get("external_ref"):
        return []
    return [
        {
            "source": REALIGN_SOURCES.get(str(payload.get("kind")), "jira"),
            "ref": str(payload["external_ref"]),
            "url": payload.get("external_url"),
            "excerpt": None,
            "occurred_at": occurred_at,
        }
    ]


def _extract_evidence(
    event_type: str, payload: dict[str, Any], occurred_at: datetime
) -> list[dict[str, Any]]:
    realignment = _realignment_evidence(event_type, payload, occurred_at)
    if realignment:
        return realignment
    raw_evidence = payload.get("evidence")
    if isinstance(raw_evidence, list):
        items: list[dict[str, Any]] = []
        for entry in raw_evidence:
            if isinstance(entry, dict) and entry.get("ref"):
                items.append(
                    {
                        "source": str(entry.get("source") or "unknown"),
                        "ref": str(entry["ref"]),
                        "url": entry.get("url"),
                        "excerpt": entry.get("excerpt"),
                        "occurred_at": entry.get("occurred_at") or occurred_at,
                    }
                )
        return items
    if event_type == "decision_created":
        decision_data = payload.get("decision")
        if isinstance(decision_data, dict):
            source = decision_data.get("source")
            if isinstance(source, dict) and source.get("ref"):
                return [
                    {
                        "source": str(source.get("kind") or "spec"),
                        "ref": str(source["ref"]),
                        "url": source.get("url"),
                        "excerpt": decision_data.get("quote"),
                        "occurred_at": occurred_at,
                    }
                ]
    return []


def _pending_evidence(entry: Mapping[str, Any], fallback_at: datetime) -> PendingEvidence:
    return PendingEvidence.model_validate(
        {
            "source": str(entry.get("source") or "jira"),
            "ref": str(entry["ref"]),
            "url": entry.get("url"),
            "excerpt": str(entry.get("excerpt") or ""),
            "nli": str(entry.get("nli") or "neutral"),
            "committed": bool(entry.get("committed", False)),
            "occurred_at": entry.get("occurred_at") or fallback_at,
        }
    )


def _optional_uuid(value: Any) -> UUID | None:
    if value is None:
        return None
    return value if isinstance(value, UUID) else UUID(str(value))


TRANSITION_EVENT_TYPES = ("transition_proposed", "evidence_added", "transition_reviewed")
REALIGNMENT_EVENT_TYPES = ("realignment_previewed", "realignment_executed", "realignment_stale")


def _build_pending_transition(
    decision: Decision,
    transition_events: Sequence[Mapping[Any, Any]],
    board_url: str | None,
) -> PendingTransition:
    proposed = next(row for row in transition_events if row["type"] == "transition_proposed")
    proposed_payload: dict[str, Any] = proposed["payload"] or {}
    raw_from = proposed_payload.get("from_state")
    from_state = DecisionState(raw_from) if raw_from else None
    to_state = DecisionState(proposed_payload["to_state"])
    relation: Relation = proposed_payload["relation"]
    new_statement: str | None = proposed_payload.get("new_statement")
    new_tile_id = _optional_uuid(proposed_payload.get("new_tile_id"))
    confidence = float(proposed_payload.get("confidence") or 0.0)
    last_seq = int(proposed["seq"])
    evidence_list = [
        _pending_evidence(entry, proposed["occurred_at"])
        for entry in (proposed_payload.get("evidence") or [])
        if isinstance(entry, Mapping) and entry.get("ref")
    ]
    for row in transition_events:
        last_seq = max(last_seq, int(row["seq"]))
        if row["type"] != "evidence_added":
            continue
        payload: dict[str, Any] = row["payload"] or {}
        to_state = DecisionState(payload["to_state"])
        relation = payload["relation"]
        if to_state == DecisionState.SUPERSEDED:
            if payload.get("new_statement"):
                new_statement = str(payload["new_statement"])
        else:
            new_statement = None
        new_tile_id = _optional_uuid(payload.get("new_tile_id"))
        for entry in payload.get("evidence") or []:
            if isinstance(entry, Mapping) and entry.get("ref"):
                evidence_list.append(_pending_evidence(entry, row["occurred_at"]))
                if entry.get("confidence"):
                    confidence = float(entry["confidence"])
    return PendingTransition(
        transition_id=proposed["id"],
        decision_id=decision.id,
        statement=decision.statement,
        from_state=from_state,
        to_state=to_state,
        relation=relation,
        new_statement=new_statement,
        new_tile_id=new_tile_id,
        pending_tile_id=decision.pending_tile_id,
        evidence=evidence_list,
        confidence=confidence,
        last_seq=last_seq,
        board_url=board_url,
    )


async def list_pending_transitions(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID
) -> list[PendingTransition]:
    decision_rows = (
        (
            await conn.execute(
                select(*eventstore.DECISION_COLUMNS).where(
                    decisions.c.tenant_id == tenant_id,
                    decisions.c.board_id == board_id,
                    decisions.c.open_transition_id.is_not(None),
                    decisions.c.dismissed_at.is_(None),
                )
            )
        )
        .mappings()
        .all()
    )
    if not decision_rows:
        return []
    open_decisions = [eventstore.decision_from_row(row) for row in decision_rows]
    site_url, project_key, app_id, environment_id = await _url_context(conn, tenant_id, board_id)
    event_rows = (
        (
            await conn.execute(
                select(
                    events.c.id,
                    events.c.seq,
                    events.c.type,
                    events.c.decision_id,
                    events.c.occurred_at,
                    events.c.payload,
                )
                .where(
                    events.c.tenant_id == tenant_id,
                    events.c.board_id == board_id,
                    events.c.decision_id.in_([d.id for d in open_decisions]),
                    events.c.type.in_(TRANSITION_EVENT_TYPES),
                )
                .order_by(events.c.seq)
            )
        )
        .mappings()
        .all()
    )
    by_transition: dict[UUID, list[Mapping[Any, Any]]] = {}
    for row in event_rows:
        if row["type"] == "transition_proposed":
            key = row["id"]
        else:
            key = _optional_uuid((row["payload"] or {}).get("transition_id"))
        if key is not None:
            by_transition.setdefault(key, []).append(row)
    items: list[PendingTransition] = []
    for decision in open_decisions:
        if decision.open_transition_id is None:
            continue
        transition_events = by_transition.get(decision.open_transition_id)
        if not transition_events:
            continue
        board_url = _board_url(site_url, project_key, app_id, environment_id, decision.id)
        items.append(_build_pending_transition(decision, transition_events, board_url))
    links = await source_links.link_context(conn, tenant_id, board_id)
    items = [_with_evidence_urls(item, links) for item in items]
    items.sort(key=lambda item: (-item.confidence, item.last_seq))
    return items


def _with_evidence_urls(
    item: PendingTransition, links: source_links.LinkContext
) -> PendingTransition:
    evidence = [
        entry.model_copy(
            update={"url": entry.url or source_links.source_url(entry.ref, entry.source, links)}
        )
        for entry in item.evidence
    ]
    return item.model_copy(update={"evidence": evidence})


async def _is_live_tile(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, tile_id: UUID
) -> bool:
    found = (
        await conn.execute(
            select(tiles.c.id).where(
                tiles.c.id == tile_id,
                tiles.c.board_id == board_id,
                tiles.c.tenant_id == tenant_id,
                tiles.c.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    return found is not None


async def _refresh_decision_embedding(
    engine: AsyncEngine, tenant_id: UUID, decision_id: UUID, statement: str
) -> None:
    try:
        async with budget.scope(engine, tenant_id):
            vectors = await embeddings.embed([statement])
    except (budget.BudgetExceeded, ModelUnavailable):
        return
    if not vectors:
        return
    async with connect(engine) as conn:
        await conn.execute(
            update(decisions)
            .where(decisions.c.id == decision_id, decisions.c.tenant_id == tenant_id)
            .values(embedding=[float(value) for value in vectors[0]])
        )


async def load_transition_events(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    decision_id: UUID,
    transition_id: UUID,
) -> list[Mapping[Any, Any]]:
    event_rows = (
        (
            await conn.execute(
                select(
                    events.c.id,
                    events.c.seq,
                    events.c.type,
                    events.c.occurred_at,
                    events.c.payload,
                )
                .where(
                    events.c.tenant_id == tenant_id,
                    events.c.board_id == board_id,
                    events.c.decision_id == decision_id,
                    events.c.type.in_(TRANSITION_EVENT_TYPES + REALIGNMENT_EVENT_TYPES),
                )
                .order_by(events.c.seq)
            )
        )
        .mappings()
        .all()
    )
    transition_events: list[Mapping[Any, Any]] = []
    for row in event_rows:
        payload = row["payload"] or {}
        if row["type"] == "transition_proposed" and row["id"] == transition_id:
            transition_events.append(row)
        elif (
            row["type"] != "transition_proposed"
            and _optional_uuid(payload.get("transition_id")) == transition_id
        ):
            transition_events.append(row)
    return transition_events


async def _build_review_facts(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    decision: Decision,
    transition_id: UUID,
    snapshot: PendingTransition,
    outcome: Literal["confirmed", "corrected"],
    correction: Correction | None,
) -> tuple[list[Fact], bool]:
    facts: list[Fact] = []
    if outcome == "confirmed":
        applied_statement = (
            snapshot.new_statement if snapshot.to_state == DecisionState.SUPERSEDED else None
        )
        facts.append(
            TransitionReviewed(
                transition_id=transition_id,
                decision_id=decision.id,
                outcome="confirmed",
                confirmed_state=snapshot.to_state,
                new_statement=applied_statement,
            )
        )
        if (
            snapshot.new_tile_id is not None
            and snapshot.new_tile_id != decision.tile_id
            and await _is_live_tile(conn, tenant_id, board_id, snapshot.new_tile_id)
        ):
            facts.append(
                DecisionMoved(
                    decision_id=decision.id,
                    from_tile=decision.tile_id,
                    to_tile=snapshot.new_tile_id,
                    manual=False,
                )
            )
        return facts, False
    if correction is None:
        raise ApiError(422, "validation_error", "Correction fields are required")
    if correction.state is None and decision.origin != "emerged":
        raise ApiError(
            422,
            "validation_error",
            "State is required for baseline decisions",
            detail=[{"loc": ["body", "state"], "msg": "State is required for baseline decisions"}],
        )
    if correction.tile_id is not None and not await _is_live_tile(
        conn, tenant_id, board_id, correction.tile_id
    ):
        raise ApiError(404, "not_found", f"Tile {correction.tile_id} not found")
    dismissed_at = (
        datetime.now(UTC) if correction.state is None and decision.origin == "emerged" else None
    )
    facts.append(
        TransitionReviewed(
            transition_id=transition_id,
            decision_id=decision.id,
            outcome="corrected",
            corrected_state=correction.state,
            corrected_statement=correction.statement,
            corrected_tile_id=correction.tile_id,
            dismissed_at=dismissed_at,
        )
    )
    tile_changed = dismissed_at is None and correction.tile_id != decision.tile_id
    if tile_changed:
        facts.append(
            DecisionMoved(
                decision_id=decision.id,
                from_tile=decision.tile_id,
                to_tile=correction.tile_id,
                manual=True,
            )
        )
    return facts, tile_changed


async def _record_correction_examples(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    decision: Decision,
    snapshot: PendingTransition,
    correction: Correction,
    actor: str,
    review_event_id: UUID,
    tile_changed: bool,
) -> None:
    await conn.execute(
        labeled_examples.insert().values(
            tenant_id=tenant_id,
            board_id=board_id,
            kind="relation",
            input={
                "decision_id": str(decision.id),
                "statement": decision.statement,
                "from_state": (
                    str(snapshot.from_state) if snapshot.from_state is not None else None
                ),
                "proposed_state": str(snapshot.to_state),
                "proposed_relation": snapshot.relation,
                "evidence": [item.model_dump(mode="json") for item in snapshot.evidence],
            },
            label={
                "state": str(correction.state) if correction.state is not None else None,
                "statement": correction.statement,
            },
            actor=actor,
            source_event_id=review_event_id,
        )
    )
    if tile_changed:
        await conn.execute(
            labeled_examples.insert().values(
                tenant_id=tenant_id,
                board_id=board_id,
                kind="tile",
                input={
                    "decision_id": str(decision.id),
                    "statement": correction.statement,
                    "quote": decision.quote,
                    "from_tile": str(decision.tile_id) if decision.tile_id is not None else None,
                },
                label={
                    "tile_id": (str(correction.tile_id) if correction.tile_id is not None else None)
                },
                actor=actor,
                source_event_id=review_event_id,
            )
        )


def _stale_realignments(
    decision_id: UUID, transition_id: UUID, transition_events: Sequence[Mapping[Any, Any]]
) -> list[Fact]:
    stale: list[Fact] = []
    for row in transition_events:
        if row["type"] != "realignment_executed":
            continue
        payload: Mapping[str, Any] = row["payload"] or {}
        stale.append(
            RealignmentStale(
                transition_id=transition_id,
                decision_id=decision_id,
                preview_id=UUID(str(payload["preview_id"])),
                kind=payload["kind"],
                external_ref=payload.get("external_ref"),
                external_url=payload.get("external_url"),
            )
        )
    return stale


async def confirm_transition(
    engine: AsyncEngine,
    tenant_id: UUID,
    transition_id: UUID,
    outcome: Literal["confirmed", "corrected"],
    expected_seq: int,
    actor: str | None,
    correction: Correction | None = None,
) -> list[BoardStep]:
    if not actor or actor == "system":
        raise ApiError(403, "forbidden", "A user account is required to review a transition")
    updated_statement: str | None = None
    target_decision_id: UUID | None = None
    async with connect(engine) as conn:
        proposed = (
            (
                await conn.execute(
                    select(events.c.id, events.c.board_id, events.c.decision_id).where(
                        events.c.id == transition_id,
                        events.c.tenant_id == tenant_id,
                        events.c.type == "transition_proposed",
                    )
                )
            )
            .mappings()
            .first()
        )
        if proposed is None:
            raise ApiError(404, "not_found", f"Transition {transition_id} not found")
        board_id: UUID = proposed["board_id"]
        decision_id: UUID = proposed["decision_id"]
        board_row = (
            (
                await conn.execute(
                    select(boards)
                    .where(boards.c.id == board_id, boards.c.tenant_id == tenant_id)
                    .with_for_update()
                )
            )
            .mappings()
            .first()
        )
        if board_row is None:
            raise ApiError(404, "not_found", "Board not found")
        if board_row["status"] != "active":
            raise ApiError(409, "invalid_state", "The board is not active")
        decision_row = (
            (
                await conn.execute(
                    select(*eventstore.DECISION_COLUMNS).where(
                        decisions.c.id == decision_id,
                        decisions.c.tenant_id == tenant_id,
                        decisions.c.board_id == board_id,
                    )
                )
            )
            .mappings()
            .first()
        )
        if decision_row is None:
            raise ApiError(404, "not_found", f"Decision {decision_id} not found")
        decision = eventstore.decision_from_row(decision_row)
        if decision.last_transition_id != transition_id:
            raise ApiError(409, "invalid_state", "Only the latest transition can be reviewed")
        transition_events = await load_transition_events(
            conn, tenant_id, board_id, decision_id, transition_id
        )
        if not any(row["type"] == "transition_proposed" for row in transition_events):
            raise ApiError(404, "not_found", f"Transition {transition_id} not found")
        site_url, project_key, app_id, environment_id = await _url_context(
            conn, tenant_id, board_id
        )
        board_url = _board_url(site_url, project_key, app_id, environment_id, decision_id)
        snapshot = _build_pending_transition(decision, transition_events, board_url)
        if expected_seq != snapshot.last_seq:
            raise ApiError(
                409,
                "stale_seq",
                "The transition changed while you were reviewing it",
                detail=snapshot.model_dump(mode="json"),
            )
        facts, tile_changed = await _build_review_facts(
            conn, tenant_id, board_id, decision, transition_id, snapshot, outcome, correction
        )
        facts.extend(_stale_realignments(decision.id, transition_id, transition_events))
        await conn.execute(
            update(realign_previews)
            .where(
                realign_previews.c.tenant_id == tenant_id,
                realign_previews.c.transition_id == transition_id,
                realign_previews.c.status == "pending",
            )
            .values(status="discarded")
        )
        steps = await eventstore.append(conn, tenant_id, board_id, facts, actor)
        if outcome == "corrected" and correction is not None:
            review_event_id = (
                await conn.execute(
                    select(events.c.id).where(
                        events.c.tenant_id == tenant_id,
                        events.c.board_id == board_id,
                        events.c.seq == steps[0].seq,
                    )
                )
            ).scalar_one()
            await _record_correction_examples(
                conn,
                tenant_id,
                board_id,
                decision,
                snapshot,
                correction,
                actor,
                review_event_id,
                tile_changed,
            )
        for step in steps:
            for changed in step.changed_decisions:
                if (
                    changed.id == decision_id
                    and changed.dismissed_at is None
                    and changed.statement != decision.statement
                ):
                    updated_statement = changed.statement
                    target_decision_id = decision_id
    if updated_statement is not None and target_decision_id is not None:
        await _refresh_decision_embedding(engine, tenant_id, target_decision_id, updated_statement)
    if _waits_for_reassign(steps, decision_id):
        await queue.enqueue(engine, tenant_id, board_id, "reassign_tiles")
    return steps


def _waits_for_reassign(steps: Sequence[BoardStep], decision_id: UUID) -> bool:
    latest: Decision | None = None
    for step in steps:
        for changed in step.changed_decisions:
            if changed.id == decision_id:
                latest = changed
    return (
        latest is not None
        and latest.needs_reassign
        and latest.open_transition_id is None
        and latest.dismissed_at is None
    )


async def get_decision_history(
    conn: AsyncConnection,
    tenant_id: UUID,
    decision_id: UUID,
) -> dict[str, Any]:
    decision_row = (
        (
            await conn.execute(
                select(*eventstore.DECISION_COLUMNS).where(
                    decisions.c.id == decision_id,
                    decisions.c.tenant_id == tenant_id,
                )
            )
        )
        .mappings()
        .first()
    )
    if decision_row is None:
        raise ApiError(404, "not_found", f"Decision {decision_id} not found")
    board_id = decision_row["board_id"]
    site_url, project_key, app_id, environment_id = await _url_context(conn, tenant_id, board_id)
    board_url = _board_url(site_url, project_key, app_id, environment_id, decision_id)
    tile_rows = (
        await conn.execute(
            select(tiles.c.id, tiles.c.title).where(
                tiles.c.tenant_id == tenant_id,
                tiles.c.board_id == board_id,
            )
        )
    ).all()
    tile_titles = {str(row.id): row.title for row in tile_rows}
    links = await source_links.link_context(conn, tenant_id, board_id)
    event_rows = (
        (
            await conn.execute(
                select(
                    events.c.seq,
                    events.c.type,
                    events.c.occurred_at,
                    events.c.actor,
                    events.c.payload,
                )
                .where(
                    events.c.tenant_id == tenant_id,
                    events.c.board_id == board_id,
                    events.c.decision_id == decision_id,
                )
                .order_by(events.c.seq)
            )
        )
        .mappings()
        .all()
    )
    decision = eventstore.decision_from_row(decision_row)
    first_contact_payloads = [
        row["payload"] for row in event_rows if row["type"] == "first_contact"
    ]
    first_contact_detail = (
        await first_contact.describe(
            conn,
            tenant_id,
            board_id,
            fact_payload=first_contact_payloads[-1] or {},
            decision_origin=str(decision.origin),
            decision_events=[dict(row) for row in event_rows],
        )
        if first_contact_payloads
        else None
    )
    facts = [
        {
            "seq": row["seq"],
            "type": row["type"],
            "occurred_at": row["occurred_at"],
            "actor": row["actor"],
            "summary": _summarize_fact(row["type"], row["payload"], tile_titles),
            "evidence": [
                source_links.with_url(entry, links)
                for entry in _extract_evidence(row["type"], row["payload"], row["occurred_at"])
            ],
        }
        for row in event_rows
    ]
    return {
        "decision": {
            "id": decision.id,
            "statement": decision.statement,
            "spec_statement": decision.spec_statement,
            "state": decision.state,
            "tile_id": decision.tile_id,
            "first_contact_at": decision.first_contact_at,
            "board_url": board_url,
        },
        "facts": facts,
        "first_contact": first_contact_detail,
    }


DRIFT_CHANGE_LIMIT = 20
CHECK_MATCH_LIMIT = 3
CHECK_RELATIONS: dict[str, Relation] = {"contradict": "challenges", "entail": "confirms"}


def _in_drift(decision: Decision) -> bool:
    return (
        decision.dismissed_at is None
        and decision.state != DecisionState.CONFIRMED
        and decision.accepted_at is None
    )


async def _board_decisions(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, ids: Sequence[UUID] | None = None
) -> dict[UUID, Decision]:
    query = select(*eventstore.DECISION_COLUMNS).where(
        decisions.c.tenant_id == tenant_id, decisions.c.board_id == board_id
    )
    if ids is not None:
        query = query.where(decisions.c.id.in_(list(ids)))
    rows = (await conn.execute(query)).mappings().all()
    return {row["id"]: eventstore.decision_from_row(row) for row in rows}


async def get_drift_summary(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, since: datetime
) -> dict[str, Any]:
    site_url, project_key, app_id, environment_id = await _url_context(conn, tenant_id, board_id)
    tile_rows = (
        await conn.execute(
            select(tiles.c.id, tiles.c.title)
            .where(
                tiles.c.tenant_id == tenant_id,
                tiles.c.board_id == board_id,
                tiles.c.deleted_at.is_(None),
            )
            .order_by(tiles.c.title)
        )
    ).all()
    board_decisions = await _board_decisions(conn, tenant_id, board_id)
    drift_counts: dict[UUID | None, int] = {}
    for decision in board_decisions.values():
        if _in_drift(decision):
            drift_counts[decision.tile_id] = drift_counts.get(decision.tile_id, 0) + 1
    summary_tiles: list[dict[str, Any]] = [
        {"tile_id": row.id, "title": row.title, "drift_count": drift_counts.get(row.id, 0)}
        for row in tile_rows
    ]
    if drift_counts.get(None):
        summary_tiles.append({"tile_id": None, "title": "Other", "drift_count": drift_counts[None]})
    event_rows = (
        (
            await conn.execute(
                select(
                    events.c.decision_id,
                    events.c.type,
                    events.c.occurred_at,
                    events.c.payload,
                )
                .where(
                    events.c.tenant_id == tenant_id,
                    events.c.board_id == board_id,
                    events.c.type.in_(TRANSITION_EVENT_TYPES),
                    events.c.occurred_at >= since,
                )
                .order_by(events.c.occurred_at.desc(), events.c.seq.desc())
                .limit(DRIFT_CHANGE_LIMIT)
            )
        )
        .mappings()
        .all()
    )
    reviewed_ids = {
        _optional_uuid((row["payload"] or {}).get("transition_id"))
        for row in event_rows
        if row["type"] == "transition_reviewed"
    }
    proposed_relations: dict[UUID | None, Any] = {}
    if reviewed_ids:
        proposed_rows = await conn.execute(
            select(events.c.id, events.c.payload).where(
                events.c.tenant_id == tenant_id,
                events.c.id.in_([item for item in reviewed_ids if item is not None]),
            )
        )
        proposed_relations = {row.id: (row.payload or {}).get("relation") for row in proposed_rows}
    changes: list[dict[str, Any]] = []
    for row in event_rows:
        changed = board_decisions.get(row["decision_id"])
        if changed is None:
            continue
        payload = row["payload"] or {}
        relation = payload.get("relation")
        if relation is None:
            relation = proposed_relations.get(_optional_uuid(payload.get("transition_id")))
        changes.append(
            {
                "decision_id": changed.id,
                "statement": changed.statement,
                "state": changed.state,
                "relation": relation,
                "occurred_at": row["occurred_at"],
                "board_url": _board_url(site_url, project_key, app_id, environment_id, changed.id),
            }
        )
    return {
        "tiles": summary_tiles,
        "changes": changes,
        "board_url": _board_page_url(site_url, project_key, app_id, environment_id),
    }


def _stronger(
    current: classify.RelationVerdict | None, candidate: classify.RelationVerdict
) -> bool:
    if current is None:
        return True
    if (candidate.nli == "contradict") != (current.nli == "contradict"):
        return candidate.nli == "contradict"
    return candidate.confidence > current.confidence


async def check_against_spec(
    engine: AsyncEngine, tenant_id: UUID, board_id: UUID, text: str
) -> dict[str, Any]:
    verdicts: dict[UUID, classify.RelationVerdict] = {}
    async with budget.scope(engine, tenant_id):
        await budget.check_current()
        async with synchronous_calls():
            extracted = await extraction.extract_from_change(text)
            statements = [item.statement for item in extracted] or [text]
            vectors = await embeddings.embed(statements)
            for statement, vector in zip(statements, vectors, strict=True):
                async with connect(engine) as conn:
                    found = await retrieval.candidates(conn, tenant_id, board_id, vector)
                for candidate, verdict in await classify.classify(statement, found, text):
                    if verdict.nli not in CHECK_RELATIONS:
                        continue
                    if _stronger(verdicts.get(candidate.decision_id), verdict):
                        verdicts[candidate.decision_id] = verdict
    async with connect(engine) as conn:
        site_url, project_key, app_id, environment_id = await _url_context(
            conn, tenant_id, board_id
        )
        matched = await _board_decisions(conn, tenant_id, board_id, list(verdicts))
    ordered = sorted(
        (item for item in verdicts.items() if item[0] in matched),
        key=lambda item: (item[1].nli != "contradict", -item[1].confidence),
    )[:CHECK_MATCH_LIMIT]
    matches: list[dict[str, Any]] = []
    for decision_id, verdict in ordered:
        decision = matched[decision_id]
        source = decision.source or {}
        matches.append(
            {
                "decision_id": decision.id,
                "statement": decision.statement,
                "quote": decision.quote,
                "section": source.get("section"),
                "relation": CHECK_RELATIONS[verdict.nli],
                "confidence": verdict.confidence,
                "board_url": _board_url(site_url, project_key, app_id, environment_id, decision.id),
            }
        )
    status = (
        "contradiction"
        if any(match["relation"] == "challenges" for match in matches)
        else "consistent"
    )
    return {"status": status, "matches": matches}
