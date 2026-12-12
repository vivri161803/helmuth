from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.config import get_settings
from helmuth.db.engine import connect
from helmuth.db.tables import boards, decisions, link_map, realign_previews, tenants
from helmuth.domain.models import (
    BaselineUpdated,
    BoardStep,
    Decision,
    DecisionState,
    Fact,
    RealignKind,
    RealignmentExecuted,
    RealignmentPreviewed,
)
from helmuth.ingest import storage
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.ingest.confluence import ConfluenceClient, ConfluencePage
from helmuth.ingest.jira import JiraClient
from helmuth.ingest.markers import MARKER_KEY
from helmuth.models import budget, embeddings, judge, prompts
from helmuth.models.llm import synchronous_calls
from helmuth.pipeline import retrieval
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


class SpecRewrite(BaseModel):
    new_text: str


@dataclass(frozen=True)
class SpecAnchor:
    page_id: str
    quote: str
    section: str | None


@dataclass(frozen=True)
class ExternalWrite:
    ref: str
    version: int | None
    api_link: str | None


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
    return SUGGESTED_ACTION.get(decision.state) == kind


def _check_update_spec(decision: Decision) -> None:
    if not get_settings().confluence_write_enabled:
        raise ApiError(
            409, "action_unavailable", "Updating the specification is turned off on this site"
        )
    if decision.state == DecisionState.NEW:
        return
    source = decision.source or {}
    if source.get("kind") != "confluence" or not source.get("ref") or not decision.quote:
        raise ApiError(
            409,
            "action_unavailable",
            "Only a decision that comes from a Confluence page can update the specification",
        )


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


def _confluence(ctx: RequestContext, token: str) -> ConfluenceClient:
    return ConfluenceClient(cloud_id_from_api_base_url(ctx.invocation.api_base_url), token)


def _confluence_failure(error: Exception) -> ApiError:
    if isinstance(error, AtlassianError) and error.status == 403:
        return ApiError(403, "forbidden", "Confluence refused the write: you cannot edit this page")
    if isinstance(error, AtlassianTokenRejected):
        return ApiError(
            403, "forbidden", "Confluence refused the write: your authorization expired"
        )
    return ApiError(502, "upstream_error", "Confluence did not complete the request")


def _stale_page() -> ApiError:
    return ApiError(
        409, "stale_page_version", "The page changed after the preview, ask for a new preview"
    )


async def _decision_vector(ctx: RequestContext, decision: Decision) -> list[float] | None:
    async with connect(ctx.engine) as conn:
        stored = (
            await conn.execute(
                select(decisions.c.embedding).where(
                    decisions.c.id == decision.id, decisions.c.tenant_id == ctx.tenant_id
                )
            )
        ).scalar_one_or_none()
    if stored is not None:
        return [float(value) for value in stored]
    vectors = await embeddings.embed([decision.statement])
    return [float(value) for value in vectors[0]] if vectors else None


async def _nearest_confluence_anchor(ctx: RequestContext, target: Target) -> SpecAnchor:
    vector = await _decision_vector(ctx, target.decision)
    if vector is not None:
        async with connect(ctx.engine) as conn:
            found = await retrieval.candidates(conn, ctx.tenant_id, target.board["id"], vector)
            ids = [c.decision_id for c in found if c.decision_id != target.decision.id]
            rows = (
                (
                    await conn.execute(
                        select(decisions.c.id, decisions.c.quote, decisions.c.source).where(
                            decisions.c.tenant_id == ctx.tenant_id, decisions.c.id.in_(ids)
                        )
                    )
                )
                .mappings()
                .all()
                if ids
                else []
            )
        by_id = {row["id"]: row for row in rows}
        for decision_id in ids:
            row = by_id.get(decision_id)
            source = (row["source"] if row else None) or {}
            if row and row["quote"] and source.get("kind") == "confluence" and source.get("ref"):
                return SpecAnchor(str(source["ref"]), str(row["quote"]), source.get("section"))
    raise ApiError(
        409,
        "action_unavailable",
        "No paragraph of a Confluence page is close enough to place this decision",
    )


async def _spec_anchor(ctx: RequestContext, target: Target) -> SpecAnchor:
    decision = target.decision
    if decision.state == DecisionState.NEW:
        return await _nearest_confluence_anchor(ctx, target)
    source = decision.source or {}
    return SpecAnchor(str(source["ref"]), str(decision.quote), source.get("section"))


def _evidence_text(target: Target) -> str:
    lines: list[str] = []
    for row in target.transition_events:
        rationale = (row["payload"] or {}).get("rationale")
        if row["type"] == "transition_proposed" and rationale:
            lines.append(str(rationale))
    for entry in _evidence_entries(target.transition_events):
        excerpt = entry.get("excerpt") or entry.get("summary") or ""
        lines.append(f"- {entry['ref']}: {excerpt}".rstrip(": "))
    return "\n".join(lines) or "(none)"


async def _read_spec_page(ctx: RequestContext, page_id: str) -> ConfluencePage:
    token = ctx.invocation.system_token or ctx.invocation.user_token
    if not token:
        raise ApiError(502, "upstream_error", "No authorization to read the specification page")
    try:
        return await _confluence(ctx, token).read_page(page_id)
    except (AtlassianError, AtlassianTokenRejected) as error:
        raise ApiError(
            502, "upstream_error", "Confluence did not return the specification page"
        ) from error


async def _rewrite(ctx: RequestContext, target: Target, paragraph: str) -> str:
    decision = target.decision
    prompt = prompts.spec_rewrite(
        str(decision.state),
        paragraph,
        decision.spec_statement or decision.statement,
        decision.statement,
        _evidence_text(target),
    )
    async with budget.scope(ctx.engine, ctx.tenant_id):
        await budget.check_current()
        async with synchronous_calls():
            result = await judge.call(SpecRewrite, prompt)
    text = " ".join(result.new_text.split())
    if not text:
        raise ApiError(502, "upstream_error", "The model did not propose a new paragraph")
    return text


async def _spec_body(ctx: RequestContext, target: Target) -> dict[str, Any]:
    async with budget.scope(ctx.engine, ctx.tenant_id):
        await budget.check_current()
        async with synchronous_calls():
            anchor = await _spec_anchor(ctx, target)
    page = await _read_spec_page(ctx, anchor.page_id)
    block = storage.find_block(page.storage_html, anchor.quote)
    if block is None:
        raise ApiError(
            409,
            "action_unavailable",
            "The paragraph of this decision is no longer in the specification page",
        )
    new_text = await _rewrite(ctx, target, block.text)
    append = target.decision.state == DecisionState.NEW
    diff = (
        [{"op": "equal", "text": block.text}, {"op": "insert", "text": new_text}]
        if append
        else storage.word_diff(block.text, new_text)
    )
    return {
        "page_id": page.id,
        "page_title": page.title,
        "page_version": page.version,
        "old_block": block.text,
        "new_text": new_text,
        "diff": diff,
        "model_generated": True,
        "drops_formatting": block.has_markup and not append,
        "mode": "append" if append else "replace",
        "anchor_quote": anchor.quote,
        "section": anchor.section,
    }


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
    elif kind == "update_spec":
        _check_update_spec(target.decision)
        body = await _spec_body(ctx, target)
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


def _external_url(kind: str, site_url: str | None, written: ExternalWrite) -> str | None:
    if not site_url:
        return written.api_link
    base = site_url.rstrip("/")
    if kind == "update_spec":
        return f"{base}/wiki/pages/viewpage.action?pageId={written.ref}"
    return f"{base}/browse/{written.ref}"


async def _write_spec(ctx: RequestContext, row: Mapping[Any, Any]) -> ExternalWrite:
    token = ctx.invocation.user_token
    if not token:
        raise ApiError(403, "forbidden", "Confluence refused the write: no user authorization")
    body: Mapping[Any, Any] = row["body"]
    page_id = str(body["page_id"])
    expected = int(body["page_version"])
    client = _confluence(ctx, token)
    try:
        page = await client.read_page(page_id)
    except (AtlassianError, AtlassianTokenRejected) as error:
        raise _confluence_failure(error) from error
    if page.version != expected:
        raise _stale_page()
    block = storage.find_block(page.storage_html, str(body["anchor_quote"]))
    if block is None:
        raise _stale_page()
    text = str(body["new_text"])
    updated = (
        storage.insert_after_block(page.storage_html, block, text)
        if body.get("mode") == "append"
        else storage.replace_block(page.storage_html, block, text)
    )
    try:
        await client.write_version(page_id, page.title, updated, expected + 1)
    except AtlassianError as error:
        if error.status == 409:
            raise _stale_page() from error
        raise _confluence_failure(error) from error
    except AtlassianTokenRejected as error:
        raise _confluence_failure(error) from error
    return ExternalWrite(ref=page_id, version=expected + 1, api_link=None)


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
    conn: AsyncConnection, preview_id: UUID, external: ExternalWrite, url: str | None
) -> Mapping[Any, Any]:
    written: Mapping[Any, Any] = (
        (
            await conn.execute(
                update(realign_previews)
                .where(realign_previews.c.id == preview_id)
                .values(
                    status="external_done",
                    external_ref=external.ref,
                    external_url=url,
                    external_version=external.version,
                )
                .returning(realign_previews)
            )
        )
        .mappings()
        .one()
    )
    return written


async def _write_external(ctx: RequestContext, preview_id: UUID) -> Mapping[Any, Any]:
    written: ExternalWrite | None = None
    kind = ""
    try:
        async with connect(ctx.engine) as conn:
            row = await _load_preview(conn, ctx, preview_id, lock=True)
            _check_executable(row)
            kind = str(row["kind"])
            if row["status"] == "external_done":
                if kind == "open_ticket":
                    await _ensure_marker(ctx, row)
                return row
            target = await _load_target(conn, ctx, row["decision_id"], row["transition_id"])
            _check_available(target.decision, row["kind"])
            if kind == "accept":
                return row
            if kind == "update_spec":
                _check_update_spec(target.decision)
                written = await _write_spec(ctx, row)
            else:
                key, api_link = await _create_ticket(ctx, row)
                written = ExternalWrite(ref=key, version=None, api_link=api_link)
            site_url = await _site_url(conn, ctx)
            return await _mark_external_done(
                conn, preview_id, written, _external_url(kind, site_url, written)
            )
    except ApiError:
        raise
    except Exception:
        if written is None:
            raise
        async with connect(ctx.engine) as conn:
            return await _mark_external_done(
                conn,
                preview_id,
                written,
                _external_url(kind, ctx.invocation.site_url, written),
            )


async def _baseline_update(
    conn: AsyncConnection, ctx: RequestContext, row: Mapping[Any, Any]
) -> BaselineUpdated:
    decision_row = (
        (
            await conn.execute(
                select(*eventstore.DECISION_COLUMNS).where(
                    decisions.c.id == row["decision_id"], decisions.c.tenant_id == ctx.tenant_id
                )
            )
        )
        .mappings()
        .one()
    )
    decision = eventstore.decision_from_row(decision_row)
    return BaselineUpdated(
        decision_id=decision.id,
        statement=decision.statement,
        new_quote=str(row["body"]["new_text"]),
        document_ref=str(row["external_ref"]),
        version=int(row["external_version"]),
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
        facts: list[Fact] = []
        if row["kind"] == "update_spec":
            facts.append(await _baseline_update(conn, ctx, row))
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
        facts.append(fact)
        steps = await eventstore.append(conn, ctx.tenant_id, row["board_id"], facts, actor)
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
