from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.config import get_settings
from helmuth.db.engine import connect
from helmuth.db.tables import (
    account_refs,
    boards,
    decisions,
    events,
    ingest_cursors,
    link_map,
    raw_events,
    tenants,
    tiles,
)
from helmuth.domain import aggregation
from helmuth.domain.models import (
    Decision,
    DecisionState,
    Evidence,
    EvidenceAdded,
    EvidenceAttached,
    Fact,
    TransitionProposed,
    TransitionReviewed,
)
from helmuth.ingest.adf import adf_to_text
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.ingest.grouping import Change, group
from helmuth.ingest.jira import JiraReader
from helmuth.ingest.markers import MARKER_KEY, is_generated
from helmuth.ingest.normalize import NormalizedEvent, normalize_jira, status_line, truncate
from helmuth.jobs import queue
from helmuth.jobs.registry import JobFailed, JobRun, job_handler
from helmuth.models import budget, embeddings
from helmuth.pipeline import classify, commitment, extraction, retrieval, tile_assign

JIRA = "jira"
DEMO_PROPERTIES = ["helmuth.demo_date", "helmuth.demo_comment_dates", "helmuth.demo_status_dates"]
TRACKED_FIELDS = {"status", "resolution", "labels", "summary", "description"}
CURSOR_OVERLAP = timedelta(days=1)
DOWNLOAD_DONE_PROGRESS = 40
EXCERPT_LENGTH = 300
SYSTEM_ACTOR = "system"
CHANGING_RELATIONS = {"challenges", "supersedes", "abandons"}


def _parse_jira_time(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.replace("Z", "+00:00")
    if len(text) >= 5 and text[-5] in "+-" and text[-3] != ":":
        text = f"{text[:-2]}:{text[-2:]}"
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _person(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    return value.get("displayName") or value.get("accountId")


def _account(value: Any) -> str | None:
    return value.get("accountId") if isinstance(value, dict) else None


def _status_dates(
    entries: list[dict[str, Any]], dates: list[str], fallback: str | None
) -> dict[str, str]:
    mapped: dict[str, str] = {}
    status_index = 0
    last = fallback
    for entry in entries:
        touches_status = any(item.get("field") == "status" for item in entry.get("items") or [])
        if touches_status and dates:
            last = dates[min(status_index, len(dates) - 1)]
            status_index += 1
        if last:
            mapped[str(entry["id"])] = last
    return mapped


@dataclass
class IssueRows:
    rows: list[dict[str, Any]]
    accounts: set[str]
    updated: datetime | None


class JiraDownload:
    def __init__(
        self, run: JobRun, board: dict[str, Any], reader: JiraReader, site_url: str | None
    ):
        self.run = run
        self.board = board
        self.reader = reader
        self.site_url = site_url

    def _row(
        self, kind: str, external_id: str, version: str, at: datetime, payload: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "tenant_id": self.run.tenant_id,
            "board_id": self.board["id"],
            "source": JIRA,
            "kind": kind,
            "external_id": external_id,
            "version": version,
            "occurred_at": at,
            "payload": payload,
        }

    async def issue_rows(self, issue: dict[str, Any]) -> IssueRows:
        key = str(issue["key"])
        fields = issue.get("fields") or {}
        properties = issue.get("properties") or {}
        status = fields.get("status") or {}
        resolution = fields.get("resolution") or {}
        snapshot = {
            "key": key,
            "summary": fields.get("summary") or "",
            "status": status.get("name"),
            "status_category": (status.get("statusCategory") or {}).get("key"),
            "resolution": resolution.get("name") if isinstance(resolution, dict) else None,
            "labels": list(fields.get("labels") or []),
            "url": f"{self.site_url}/browse/{key}" if self.site_url else None,
        }
        generated = is_generated(properties)
        accounts = {
            a for a in (_account(fields.get("creator")), _account(fields.get("reporter"))) if a
        }
        created = _parse_jira_time(fields.get("created")) or datetime.now(UTC)
        demo_date = properties.get("helmuth.demo_date")
        rows = [
            self._row(
                "issue",
                key,
                str(fields.get("created")),
                _parse_jira_time(demo_date) or created,
                {
                    "issue": snapshot,
                    "description": adf_to_text(fields.get("description")),
                    "author": _person(fields.get("creator")),
                    "generated": generated,
                },
            )
        ]
        comment_dates = properties.get("helmuth.demo_comment_dates") or {}
        for comment in await self.reader.comments(key):
            comment_id = str(comment["id"])
            at = _parse_jira_time(comment_dates.get(comment_id)) or _parse_jira_time(
                comment.get("created")
            )
            account = _account(comment.get("author"))
            if account:
                accounts.add(account)
            rows.append(
                self._row(
                    "comment",
                    comment_id,
                    str(comment.get("updated") or comment.get("created")),
                    at or created,
                    {
                        "issue": snapshot,
                        "body": adf_to_text(comment.get("body")),
                        "author": _person(comment.get("author")),
                        "generated": generated,
                    },
                )
            )
        entries = [
            entry
            for entry in await self.reader.changelog(key)
            if any(item.get("field") in TRACKED_FIELDS for item in entry.get("items") or [])
        ]
        simulated = _status_dates(
            entries, list(properties.get("helmuth.demo_status_dates") or []), demo_date
        )
        for entry in entries:
            entry_id = str(entry["id"])
            at = _parse_jira_time(simulated.get(entry_id)) or _parse_jira_time(entry.get("created"))
            account = _account(entry.get("author"))
            if account:
                accounts.add(account)
            rows.append(
                self._row(
                    "issue_change",
                    entry_id,
                    entry_id,
                    at or created,
                    {
                        "issue": snapshot,
                        "items": [
                            item
                            for item in entry.get("items") or []
                            if item.get("field") in TRACKED_FIELDS
                        ],
                        "author": _person(entry.get("author")),
                        "generated": generated,
                    },
                )
            )
        return IssueRows(
            rows=rows, accounts=accounts, updated=_parse_jira_time(fields.get("updated"))
        )


async def _cursor(conn: AsyncConnection, run: JobRun, board: dict[str, Any]) -> datetime:
    stored = (
        await conn.execute(
            select(ingest_cursors.c.last_source_updated_at).where(
                ingest_cursors.c.board_id == board["id"],
                ingest_cursors.c.tenant_id == run.tenant_id,
                ingest_cursors.c.source == JIRA,
            )
        )
    ).scalar_one_or_none()
    if isinstance(stored, datetime):
        return stored
    created: datetime = board["created_at"]
    if board["is_demo"]:
        return created - CURSOR_OVERLAP
    time_zero: datetime | None = board["time_zero"]
    return time_zero or created


async def _download(run: JobRun, board: dict[str, Any]) -> None:
    await run.report(phase="download", progress=0)
    token = run.tokens.get("system")
    if not token:
        raise JobFailed("token_expired")
    async with connect(run.engine) as conn:
        tenant = (
            await conn.execute(
                select(tenants.c.api_base_url, tenants.c.site_url).where(
                    tenants.c.id == run.tenant_id
                )
            )
        ).one()
        cursor = await _cursor(conn, run, board)
    reader = JiraReader(cloud_id_from_api_base_url(tenant.api_base_url), token)
    download = JiraDownload(run, board, reader, tenant.site_url)
    since = (cursor - CURSOR_OVERLAP).astimezone(UTC).strftime("%Y-%m-%d %H:%M")
    try:
        issues = await reader.search_updated(
            board["jira_project_key"], since, [*DEMO_PROPERTIES, MARKER_KEY]
        )
        rows: list[dict[str, Any]] = []
        accounts: set[str] = set()
        latest = cursor
        for index, issue in enumerate(issues, start=1):
            found = await download.issue_rows(issue)
            rows.extend(found.rows)
            accounts |= found.accounts
            if found.updated and found.updated > latest:
                latest = found.updated
            await run.report(progress=DOWNLOAD_DONE_PROGRESS * index // max(len(issues), 1))
    except AtlassianTokenRejected as error:
        raise JobFailed("token_expired") from error
    except AtlassianError as error:
        raise JobFailed("upstream_error") from error
    now = datetime.now(UTC)
    async with connect(run.engine) as conn:
        if rows:
            await conn.execute(insert(raw_events).on_conflict_do_nothing(), rows)
        for account in sorted(accounts):
            statement = insert(account_refs).values(
                tenant_id=run.tenant_id, account_id=account, last_seen_at=now
            )
            await conn.execute(
                statement.on_conflict_do_update(
                    index_elements=[account_refs.c.tenant_id, account_refs.c.account_id],
                    set_={"last_seen_at": statement.excluded.last_seen_at},
                )
            )
        cursor_row = insert(ingest_cursors).values(
            tenant_id=run.tenant_id,
            board_id=board["id"],
            source=JIRA,
            last_source_updated_at=latest,
        )
        await conn.execute(
            cursor_row.on_conflict_do_update(
                index_elements=[ingest_cursors.c.board_id, ingest_cursors.c.source],
                set_={"last_source_updated_at": cursor_row.excluded.last_source_updated_at},
            )
        )
    queue.forget_tokens(run.job_id)
    run.tokens.clear()
    await run.report(phase="process", progress=DOWNLOAD_DONE_PROGRESS)


async def _mark_processed(conn: AsyncConnection, run: JobRun, raw_ids: list[UUID]) -> None:
    if raw_ids:
        await conn.execute(
            update(raw_events)
            .where(raw_events.c.id.in_(raw_ids), raw_events.c.tenant_id == run.tenant_id)
            .values(processed_at=datetime.now(UTC))
        )


@dataclass
class PreparedChange:
    change: Change
    text: str
    committed: bool
    snapshots: dict[str, dict[str, Any]]

    @property
    def raw_ids(self) -> list[UUID]:
        return [event.raw_id for event in self.change.events]


def _prepare(change: Change, snapshots: dict[str, dict[str, Any]]) -> PreparedChange:
    involved = {ref: snapshots.get(ref) or {} for ref in change.object_refs}
    lines = [event.text for event in change.events]
    for ref, snapshot in involved.items():
        if snapshot:
            lines.append(f"{snapshot.get('key') or ref} now. {status_line(snapshot)}")
    committed = any(
        commitment.issue_committed(snapshot.get("status_category"))
        for snapshot in involved.values()
    )
    return PreparedChange(
        change=change, text="\n".join(lines), committed=committed, snapshots=involved
    )


def _evidence(prepared: PreparedChange, verdict: classify.RelationVerdict) -> Evidence:
    first = prepared.change.events[0]
    snapshot = prepared.snapshots.get(first.object_ref) or {}
    return Evidence(
        source="jira",
        ref=first.object_ref,
        url=snapshot.get("url"),
        excerpt=truncate(prepared.text, EXCERPT_LENGTH),
        occurred_at=prepared.change.last_at,
        nli=verdict.nli,
        adds_detail=verdict.adds_detail and verdict.nli == "entail",
        proposes_alternative=verdict.proposes_alternative and verdict.nli == "contradict",
        committed=prepared.committed,
        confidence=verdict.confidence,
        raw_event_ids=prepared.raw_ids,
    )


@dataclass
class Finding:
    evidence: Evidence
    verdict: classify.RelationVerdict


async def _transition_history(
    conn: AsyncConnection, run: JobRun, transition_id: UUID
) -> tuple[DecisionState | None, list[Evidence]]:
    rows = await conn.execute(
        select(events.c.id, events.c.type, events.c.payload)
        .where(
            events.c.tenant_id == run.tenant_id,
            events.c.board_id == run.board_id,
            events.c.type.in_(("transition_proposed", "evidence_added")),
        )
        .order_by(events.c.seq)
    )
    from_state: DecisionState | None = None
    gathered: list[Evidence] = []
    for row in rows:
        payload = row.payload or {}
        if row.type == "transition_proposed" and row.id == transition_id:
            raw_from = payload.get("from_state")
            from_state = DecisionState(raw_from) if raw_from else None
            gathered.extend(Evidence.model_validate(item) for item in payload.get("evidence") or [])
        elif row.type == "evidence_added" and str(payload.get("transition_id")) == str(
            transition_id
        ):
            gathered.extend(Evidence.model_validate(item) for item in payload.get("evidence") or [])
    return from_state, gathered


async def _new_tile(
    conn: AsyncConnection, run: JobRun, decision: Decision, statement: str
) -> UUID | None:
    tile_rows = [
        dict(row)
        for row in (
            await conn.execute(
                select(tiles).where(
                    tiles.c.board_id == run.board_id,
                    tiles.c.tenant_id == run.tenant_id,
                    tiles.c.deleted_at.is_(None),
                )
            )
        ).mappings()
    ]
    if not tile_rows:
        return None
    targets = [
        tile_assign.TileTarget(id=row["id"], text=tile_assign.tile_text(row)) for row in tile_rows
    ]
    vectors = await embeddings.embed([target.text for target in targets] + [statement])
    chosen = await tile_assign.assign(statement, vectors[-1], targets, vectors[:-1])
    return chosen if chosen != decision.tile_id else None


async def _facts_for(
    conn: AsyncConnection, run: JobRun, decision: Decision, finding: Finding, change: Change
) -> list[Fact]:
    evidence = finding.evidence
    relation = aggregation.relation_for(evidence)
    if decision.open_transition_id is not None:
        from_state, previous = await _transition_history(conn, run, decision.open_transition_id)
        to_state = aggregation.next_state(from_state, [*previous, evidence])
        new_statement = None
        new_tile: UUID | None = None
        if to_state == DecisionState.SUPERSEDED:
            new_statement = finding.verdict.new_statement or None
            if new_statement:
                new_tile = await _new_tile(conn, run, decision, new_statement)
        facts: list[Fact] = [
            EvidenceAdded(
                transition_id=decision.open_transition_id,
                decision_id=decision.id,
                evidence=[evidence],
                to_state=to_state,
                relation=relation,
                new_statement=new_statement,
                new_tile_id=new_tile,
            )
        ]
        if to_state == from_state and new_tile is None:
            facts.append(
                TransitionReviewed(
                    transition_id=decision.open_transition_id,
                    decision_id=decision.id,
                    outcome="confirmed",
                )
            )
        return facts
    if relation not in CHANGING_RELATIONS:
        return [EvidenceAttached(decision_id=decision.id, evidence=[evidence])]
    to_state = aggregation.next_state(decision.state, [evidence])
    new_statement = finding.verdict.new_statement if relation == "supersedes" else None
    new_tile = (
        await _new_tile(conn, run, decision, new_statement)
        if relation == "supersedes" and new_statement
        else None
    )
    transition_id = uuid4()
    proposed: list[Fact] = [
        TransitionProposed(
            transition_id=transition_id,
            decision_id=decision.id,
            from_state=decision.state,
            to_state=to_state,
            relation=relation,
            new_statement=new_statement,
            new_tile_id=new_tile,
            evidence=[evidence],
            confidence=finding.verdict.confidence,
            change_id=change.change_id,
            rationale=finding.verdict.rationale,
        )
    ]
    if to_state == decision.state and new_tile is None:
        proposed.append(
            TransitionReviewed(
                transition_id=transition_id, decision_id=decision.id, outcome="confirmed"
            )
        )
    return proposed


async def _findings(run: JobRun, prepared: PreparedChange) -> dict[UUID, Finding]:
    await budget.check_current()
    extracted = await extraction.extract_from_change(prepared.text)
    best: dict[UUID, Finding] = {}
    for item in extracted:
        vector = (await embeddings.embed([item.statement]))[0]
        async with connect(run.engine) as conn:
            assert run.board_id is not None
            found = await retrieval.candidates(conn, run.tenant_id, run.board_id, vector)
        for candidate, verdict in await classify.classify(item.statement, found, prepared.text):
            if verdict.nli == "neutral":
                continue
            finding = Finding(evidence=_evidence(prepared, verdict), verdict=verdict)
            current = best.get(candidate.decision_id)
            if current is None or verdict.confidence > current.verdict.confidence:
                best[candidate.decision_id] = finding
    return best


async def _write_change(
    run: JobRun, prepared: PreparedChange, findings: dict[UUID, Finding]
) -> None:
    assert run.board_id is not None
    async with connect(run.engine) as conn:
        await conn.execute(
            select(boards.c.id)
            .where(boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id)
            .with_for_update()
        )
        for decision_id, finding in findings.items():
            row = (
                (
                    await conn.execute(
                        select(*eventstore.DECISION_COLUMNS).where(
                            decisions.c.id == decision_id, decisions.c.tenant_id == run.tenant_id
                        )
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                continue
            decision = eventstore.decision_from_row(row)
            facts = await _facts_for(conn, run, decision, finding, prepared.change)
            await eventstore.append(
                conn,
                run.tenant_id,
                run.board_id,
                facts,
                SYSTEM_ACTOR,
                occurred_at=prepared.change.last_at,
            )
        await _mark_processed(conn, run, prepared.raw_ids)


async def _snapshots(conn: AsyncConnection, run: JobRun) -> dict[str, dict[str, Any]]:
    rows = await conn.execute(
        select(raw_events.c.payload)
        .where(
            raw_events.c.tenant_id == run.tenant_id,
            raw_events.c.board_id == run.board_id,
            raw_events.c.source == JIRA,
        )
        .order_by(raw_events.c.created_at, raw_events.c.occurred_at)
    )
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        snapshot = (row.payload or {}).get("issue") or {}
        if snapshot.get("key"):
            latest[f"jira:issue:{snapshot['key']}"] = snapshot
    return latest


async def _generated_keys(conn: AsyncConnection, run: JobRun) -> set[str]:
    rows = await conn.execute(
        select(raw_events.c.payload).where(
            raw_events.c.tenant_id == run.tenant_id,
            raw_events.c.board_id == run.board_id,
            raw_events.c.source == JIRA,
            raw_events.c.payload["generated"].as_boolean().is_(True),
        )
    )
    return {str(((row.payload or {}).get("issue") or {}).get("key")) for row in rows}


async def _process(run: JobRun, board: dict[str, Any]) -> None:
    assert run.board_id is not None
    async with connect(run.engine) as conn:
        pending = [
            dict(row)
            for row in (
                await conn.execute(
                    select(
                        raw_events.c.id,
                        raw_events.c.kind,
                        raw_events.c.occurred_at,
                        raw_events.c.payload,
                    )
                    .where(
                        raw_events.c.tenant_id == run.tenant_id,
                        raw_events.c.board_id == run.board_id,
                        raw_events.c.source == JIRA,
                        raw_events.c.processed_at.is_(None),
                    )
                    .order_by(raw_events.c.occurred_at, raw_events.c.id)
                )
            ).mappings()
        ]
        generated = await _generated_keys(conn, run)
        time_zero = board["time_zero"]
        skipped = [
            row["id"]
            for row in pending
            if (time_zero is not None and row["occurred_at"] < time_zero)
            or str(((row["payload"] or {}).get("issue") or {}).get("key")) in generated
        ]
        await _mark_processed(conn, run, skipped)
        snapshots = await _snapshots(conn, run)
        edges = [
            (row.from_ref, row.to_ref, row.relation)
            for row in await conn.execute(
                select(link_map.c.from_ref, link_map.c.to_ref, link_map.c.relation).where(
                    link_map.c.tenant_id == run.tenant_id, link_map.c.board_id == run.board_id
                )
            )
        ]
    skipped_ids = set(skipped)
    normalized: list[NormalizedEvent] = [
        normalize_jira(row["id"], row["kind"], row["occurred_at"], row["payload"] or {})
        for row in pending
        if row["id"] not in skipped_ids
    ]
    changes = group(normalized, edges, get_settings().grouping_window_days)
    span = 100 - DOWNLOAD_DONE_PROGRESS
    for index, change in enumerate(changes, start=1):
        prepared = _prepare(change, snapshots)
        findings = await _findings(run, prepared)
        await _write_change(run, prepared, findings)
        await run.report(progress=DOWNLOAD_DONE_PROGRESS + span * index // len(changes))


@job_handler("replay")
async def replay(run: JobRun) -> dict[str, Any]:
    async with connect(run.engine) as conn:
        row = (
            (
                await conn.execute(
                    select(boards).where(
                        boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id
                    )
                )
            )
            .mappings()
            .first()
        )
    if row is None:
        raise JobFailed("no_board")
    board = dict(row)
    if run.phase != "process":
        await _download(run, board)
    await _process(run, board)
    async with connect(run.engine) as conn:
        await conn.execute(
            update(boards)
            .where(boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id)
            .values(last_refresh_at=func.now())
        )
    return {}
