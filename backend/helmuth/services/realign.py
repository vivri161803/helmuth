from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import boards, decisions, link_map, realign_previews, tenants
from helmuth.domain.models import (
    BoardStep,
    Decision,
    DecisionState,
    RealignKind,
    RealignmentExecuted,
    RealignmentPreviewed,
)
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.ingest.jira import JiraClient
from helmuth.ingest.markers import MARKER_KEY
from helmuth.services import drift
from helmuth.tenancy import RequestContext

TICKET_LABEL = "helmuth"
SUMMARY_LIMIT = 200
PERSON_PREFIX = "atlassian:user:"

AVAILABLE_ACTIONS: dict[DecisionState, tuple[RealignKind, ...]] = {
    DecisionState.SUPERSEDED: ("update_spec", "open_ticket", "accept"),
    DecisionState.ABANDONED: ("update_spec", "open_ticket", "accept"),
    DecisionState.NEW: ("update_spec", "open_ticket", "accept"),
    DecisionState.CHALLENGED: ("open_ticket", "accept"),
}
SUGGESTED_ACTION: dict[DecisionState, RealignKind] = {
    DecisionState.SUPERSEDED: "update_spec",
    DecisionState.ABANDONED: "update_spec",
    DecisionState.NEW: "accept",
    DecisionState.CHALLENGED: "open_ticket",
}


@dataclass(frozen=True)
class Target:
    board: Mapping[Any, Any]
    decision: Decision
    transition_events: Sequence[Mapping[Any, Any]]


def _require_actor(ctx: RequestContext) -> str:
    actor = ctx.invocation.account_id
    if not actor or actor == "system":
        raise ApiError(403, "forbidden", "A user account is required to realign a decision")
    return actor


def _in_drift(decision: Decision) -> bool:
    return decision.state != DecisionState.CONFIRMED and decision.accepted_at is None


async def _load_target(
    conn: AsyncConnection,
    ctx: RequestContext,
    decision_id: UUID,
    transition_id: UUID,
    lock: bool = False,
) -> Target:
    query = select(boards).where(boards.c.tenant_id == ctx.tenant_id)
    if lock:
        query = query.with_for_update()
    board = (await conn.execute(query)).mappings().first()
    if board is None:
        raise ApiError(404, "not_found", "Board not found")
    if board["status"] != "active":
        raise ApiError(409, "invalid_state", "The board is not active")
    decision_row = (
        (
            await conn.execute(
                select(*eventstore.DECISION_COLUMNS).where(
                    decisions.c.id == decision_id,
                    decisions.c.tenant_id == ctx.tenant_id,
                    decisions.c.board_id == board["id"],
                )
            )
        )
        .mappings()
        .first()
    )
    if decision_row is None:
        raise ApiError(404, "not_found", f"Decision {decision_id} not found")
    decision = eventstore.decision_from_row(decision_row)
    if decision.last_transition_id != transition_id or decision.open_transition_id is not None:
        raise ApiError(
            409, "invalid_state", "Realignment needs the latest transition to be reviewed first"
        )
    transition_events = await drift.load_transition_events(
        conn, ctx.tenant_id, board["id"], decision_id, transition_id
    )
    if not any(row["type"] == "transition_reviewed" for row in transition_events):
        raise ApiError(
            409, "invalid_state", "Realignment needs the latest transition to be reviewed first"
        )
    if not _in_drift(decision):
        raise ApiError(409, "invalid_state", "The decision is not in drift")
    return Target(board=board, decision=decision, transition_events=transition_events)


def _check_available(decision: Decision, kind: RealignKind) -> bool:
    if kind not in AVAILABLE_ACTIONS.get(decision.state, ()):
        raise ApiError(
            409,
            "action_unavailable",
            f"The action {kind} is not available for a {decision.state} decision",
        )
    if kind == "update_spec":
        raise ApiError(409, "action_unavailable", "Updating the specification is not available yet")
    return SUGGESTED_ACTION.get(decision.state) == kind


def _evidence_entries(transition_events: Sequence[Mapping[Any, Any]]) -> list[Mapping[Any, Any]]:
    entries: list[Mapping[Any, Any]] = []
    seen: set[str] = set()
    for row in transition_events:
        if row["type"] not in ("transition_proposed", "evidence_added"):
            continue
        for entry in (row["payload"] or {}).get("evidence") or []:
            if isinstance(entry, Mapping) and entry.get("ref") and entry["ref"] not in seen:
                seen.add(str(entry["ref"]))
                entries.append(entry)
    return entries


def _ticket_description(
    decision: Decision, evidence: Sequence[Mapping[Any, Any]], board_url: str | None
) -> str:
    lines = [
        "Helmuth found that the work no longer matches the specification.",
        f"In the specification: {decision.spec_statement or decision.statement}",
        f"Current decision: {decision.statement}",
    ]
    if evidence:
        proofs = [
            f"- {entry['ref']}" + (f" ({entry['url']})" if entry.get("url") else "")
            for entry in evidence
        ]
        lines.append("Evidence:\n" + "\n".join(proofs))
    if board_url:
        lines.append(f"Decision on the board: {board_url}")
    return "\n\n".join(lines)


async def _latest_person(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, refs: Sequence[str]
) -> str | None:
    if not refs:
        return None
    to_ref = (
        await conn.execute(
            select(link_map.c.to_ref)
            .where(
                link_map.c.tenant_id == tenant_id,
                link_map.c.board_id == board_id,
                link_map.c.from_ref.in_(list(refs)),
                link_map.c.relation.like("person\\_%"),
                link_map.c.to_ref.like(f"{PERSON_PREFIX}%"),
            )
            .order_by(link_map.c.observed_at.desc().nulls_last())
            .limit(1)
        )
    ).scalar_one_or_none()
    return to_ref.removeprefix(PERSON_PREFIX) if to_ref else None


def _jira(ctx: RequestContext, token: str) -> JiraClient:
    return JiraClient(cloud_id_from_api_base_url(ctx.invocation.api_base_url), token)


async def _issue_type(client: JiraClient | None, project_key: str) -> dict[str, str | None]:
    if client is None:
        return {"name": "Task", "id": None}
    try:
        standard = await client.standard_issue_types(project_key)
    except (AtlassianError, AtlassianTokenRejected):
        return {"name": "Task", "id": None}
    chosen = next((kind for kind in standard if kind.get("name") == "Task"), None)
    if chosen is None and standard:
        chosen = standard[0]
    if chosen is None:
        return {"name": "Task", "id": None}
    return {"name": str(chosen.get("name") or "Task"), "id": str(chosen["id"])}


async def _assignee(
    client: JiraClient | None, project_key: str, account_id: str | None
) -> tuple[str | None, str | None]:
    if client is None or account_id is None:
        return None, None
    try:
        name = await client.assignable_user(project_key, account_id)
    except (AtlassianError, AtlassianTokenRejected):
        return None, None
    if name is None:
        return None, None
    return account_id, name


async def _ticket_body(ctx: RequestContext, target: Target) -> dict[str, Any]:
    decision = target.decision
    project_key = str(target.board["jira_project_key"])
    evidence = _evidence_entries(target.transition_events)
    async with connect(ctx.engine) as conn:
        board_url = await drift.board_url_for(conn, ctx.tenant_id, target.board["id"], decision.id)
        person = await _latest_person(
            conn, ctx.tenant_id, target.board["id"], [str(entry["ref"]) for entry in evidence]
        )
    token = ctx.invocation.user_token or ctx.invocation.system_token
    client = _jira(ctx, token) if token else None
    issue_type = await _issue_type(client, project_key)
    assignee_id, assignee_name = await _assignee(client, project_key, person)
    spec_text = decision.spec_statement or decision.statement
    return {
        "project_key": project_key,
        "issue_type": issue_type["name"],
        "issue_type_id": issue_type["id"],
        "summary": f"Realign: {spec_text[:SUMMARY_LIMIT]}",
        "description": _ticket_description(decision, evidence, board_url),
        "labels": [TICKET_LABEL],
        "assignee_account_id": assignee_id,
        "assignee_name": assignee_name,
    }


def _preview_response(row: Mapping[Any, Any]) -> dict[str, Any]:
    return {
        "preview_id": row["id"],
        "kind": row["kind"],
        "suggested": row["suggested"],
        "body": row["body"],
        "status": row["status"],
        "external_ref": row["external_ref"],
        "external_url": row["external_url"],
        "external_version": row["external_version"],
    }


async def preview(
    ctx: RequestContext,
    kind: RealignKind,
    decision_id: UUID,
    transition_id: UUID,
    reason: str | None,
) -> dict[str, Any]:
    actor = _require_actor(ctx)
    async with connect(ctx.engine) as conn:
        target = await _load_target(conn, ctx, decision_id, transition_id)
    suggested = _check_available(target.decision, kind)
    if kind == "accept":
        body: dict[str, Any] = {"reason": (reason or "").strip()}
    else:
        body = await _ticket_body(ctx, target)
    async with connect(ctx.engine) as conn:
        target = await _load_target(conn, ctx, decision_id, transition_id, lock=True)
        board_id = target.board["id"]
        await conn.execute(
            update(realign_previews)
            .where(
                realign_previews.c.tenant_id == ctx.tenant_id,
                realign_previews.c.decision_id == decision_id,
                realign_previews.c.kind == kind,
                realign_previews.c.status == "pending",
            )
            .values(status="discarded")
        )
        row = (
            (
                await conn.execute(
                    realign_previews.insert()
                    .values(
                        tenant_id=ctx.tenant_id,
                        board_id=board_id,
                        decision_id=decision_id,
                        transition_id=transition_id,
                        kind=kind,
                        body=body,
                        suggested=suggested,
                        status="pending",
                    )
                    .returning(realign_previews)
                )
            )
            .mappings()
            .one()
        )
        await eventstore.append(
            conn,
            ctx.tenant_id,
            board_id,
            [
                RealignmentPreviewed(
                    preview_id=row["id"],
                    transition_id=transition_id,
                    decision_id=decision_id,
                    kind=kind,
                    suggested=suggested,
                    preview=body,
                )
            ],
            actor,
        )
    response = _preview_response(row)
    return {key: response[key] for key in ("preview_id", "kind", "suggested", "body")}


async def _load_preview(
    conn: AsyncConnection, ctx: RequestContext, preview_id: UUID, lock: bool = False
) -> Mapping[Any, Any]:
    query = select(realign_previews).where(
        realign_previews.c.id == preview_id, realign_previews.c.tenant_id == ctx.tenant_id
    )
    if lock:
        query = query.with_for_update()
    row = (await conn.execute(query)).mappings().first()
    if row is None:
        raise ApiError(404, "not_found", f"Preview {preview_id} not found")
    return row


async def read(ctx: RequestContext, preview_id: UUID) -> dict[str, Any]:
    async with connect(ctx.engine) as conn:
        row = await _load_preview(conn, ctx, preview_id)
    return _preview_response(row)


def _check_executable(row: Mapping[Any, Any]) -> None:
    if row["status"] == "executed":
        raise ApiError(409, "invalid_state", "This action was already executed")
    if row["status"] == "discarded":
        raise ApiError(
            409, "invalid_state", "This preview is no longer valid, ask for a new preview"
        )


async def _site_url(conn: AsyncConnection, ctx: RequestContext) -> str | None:
    if ctx.invocation.site_url:
        return ctx.invocation.site_url
    stored: str | None = (
        await conn.execute(select(tenants.c.site_url).where(tenants.c.id == ctx.tenant_id))
    ).scalar_one_or_none()
    return stored


def _jira_failure(error: Exception) -> ApiError:
    if isinstance(error, AtlassianError) and error.status == 403:
        return ApiError(
            403, "forbidden", "Jira refused the write: you cannot create issues in this project"
        )
    if isinstance(error, AtlassianTokenRejected):
        return ApiError(403, "forbidden", "Jira refused the write: your authorization expired")
    return ApiError(502, "upstream_error", "Jira did not complete the write")


async def _create_ticket(ctx: RequestContext, row: Mapping[Any, Any]) -> tuple[str, str | None]:
    token = ctx.invocation.user_token
    if not token:
        raise ApiError(403, "forbidden", "Jira refused the write: no user authorization")
    body: Mapping[Any, Any] = row["body"]
    issue_type = (
        {"id": str(body["issue_type_id"])}
        if body.get("issue_type_id")
        else {"name": str(body.get("issue_type") or "Task")}
    )
    try:
        key, api_link = await _jira(ctx, token).create_issue_with_link(
            str(body["project_key"]),
            issue_type,
            str(body["summary"]),
            str(body["description"]),
            labels=list(body.get("labels") or []),
            assignee_account_id=body.get("assignee_account_id"),
            properties={MARKER_KEY: {"preview_id": str(row["id"])}},
        )
    except (AtlassianError, AtlassianTokenRejected) as error:
        raise _jira_failure(error) from error
    return key, api_link


def _ticket_url(site_url: str | None, key: str, api_link: str | None) -> str | None:
    return f"{site_url.rstrip('/')}/browse/{key}" if site_url else api_link


async def _ensure_marker(ctx: RequestContext, row: Mapping[Any, Any]) -> None:
    token = ctx.invocation.user_token
    if not token:
        raise ApiError(403, "forbidden", "Jira refused the write: no user authorization")
    client = _jira(ctx, token)
    key = str(row["external_ref"])
    try:
        if not await client.has_property(key, MARKER_KEY):
            await client.set_property(key, MARKER_KEY, {"preview_id": str(row["id"])})
    except (AtlassianError, AtlassianTokenRejected) as error:
        raise _jira_failure(error) from error


async def _mark_external_done(
    conn: AsyncConnection, preview_id: UUID, key: str, url: str | None
) -> Mapping[Any, Any]:
    written: Mapping[Any, Any] = (
        (
            await conn.execute(
                update(realign_previews)
                .where(realign_previews.c.id == preview_id)
                .values(status="external_done", external_ref=key, external_url=url)
                .returning(realign_previews)
            )
        )
        .mappings()
        .one()
    )
    return written


async def _write_external(ctx: RequestContext, preview_id: UUID) -> Mapping[Any, Any]:
    created: tuple[str, str | None] | None = None
    try:
        async with connect(ctx.engine) as conn:
            row = await _load_preview(conn, ctx, preview_id, lock=True)
            _check_executable(row)
            if row["status"] == "external_done":
                if row["kind"] == "open_ticket":
                    await _ensure_marker(ctx, row)
                return row
            target = await _load_target(conn, ctx, row["decision_id"], row["transition_id"])
            _check_available(target.decision, row["kind"])
            if row["kind"] != "open_ticket":
                return row
            created = await _create_ticket(ctx, row)
            key, api_link = created
            site_url = await _site_url(conn, ctx)
            return await _mark_external_done(
                conn, preview_id, key, _ticket_url(site_url, key, api_link)
            )
    except ApiError:
        raise
    except Exception:
        if created is None:
            raise
        key, api_link = created
        async with connect(ctx.engine) as conn:
            return await _mark_external_done(
                conn, preview_id, key, _ticket_url(ctx.invocation.site_url, key, api_link)
            )


async def _record_execution(
    ctx: RequestContext, preview_id: UUID, actor: str
) -> tuple[Mapping[Any, Any], list[BoardStep]]:
    async with connect(ctx.engine) as conn:
        row = await _load_preview(conn, ctx, preview_id, lock=True)
        _check_executable(row)
        if row["status"] == "pending":
            await _load_target(conn, ctx, row["decision_id"], row["transition_id"], lock=True)
        body: Mapping[Any, Any] = row["body"]
        fact = RealignmentExecuted(
            preview_id=row["id"],
            transition_id=row["transition_id"],
            decision_id=row["decision_id"],
            kind=row["kind"],
            executed_at=datetime.now(UTC),
            reason=body.get("reason") if row["kind"] == "accept" else None,
            external_ref=row["external_ref"],
            external_url=row["external_url"],
            external_version=row["external_version"],
        )
        steps = await eventstore.append(conn, ctx.tenant_id, row["board_id"], [fact], actor)
        executed = (
            (
                await conn.execute(
                    update(realign_previews)
                    .where(realign_previews.c.id == preview_id)
                    .values(status="executed")
                    .returning(realign_previews)
                )
            )
            .mappings()
            .one()
        )
    return executed, steps


async def execute(ctx: RequestContext, preview_id: UUID) -> dict[str, Any]:
    actor = _require_actor(ctx)
    written = await _write_external(ctx, preview_id)
    try:
        executed, steps = await _record_execution(ctx, preview_id, actor)
    except ApiError:
        raise
    except Exception as error:
        if written["status"] != "external_done":
            raise
        raise ApiError(
            502,
            "upstream_error",
            "The write succeeded but recording it failed, try again to complete it",
            detail={"status": "external_done"},
        ) from error
    return {
        "status": "executed",
        "external_ref": executed["external_ref"],
        "external_url": executed["external_url"],
        "external_version": executed["external_version"],
        "steps": steps,
    }
