from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.db.tables import boards, decisions, events, link_map, raw_events
from helmuth.domain.models import FirstContact

EVIDENCE_EVENT_TYPES = ("transition_proposed", "evidence_added", "evidence_attached")
CODE_RELATIONS = ("issue_pr", "issue_commit")
ISSUE_PREFIX = "jira:issue:"
PR_PREFIX = "bitbucket:pr:"
COMMIT_PREFIX = "bitbucket:commit:"


async def compute(conn: AsyncConnection, tenant_id: UUID, board_id: UUID) -> list[FirstContact]:
    decision_ids = [
        row.id
        for row in await conn.execute(
            select(decisions.c.id)
            .where(
                decisions.c.tenant_id == tenant_id,
                decisions.c.board_id == board_id,
                decisions.c.first_contact_at.is_(None),
                decisions.c.dismissed_at.is_(None),
            )
            .order_by(decisions.c.created_at, decisions.c.id)
        )
    ]
    if not decision_ids:
        return []
    event_rows = await conn.execute(
        select(events.c.decision_id, events.c.payload).where(
            events.c.tenant_id == tenant_id,
            events.c.board_id == board_id,
            events.c.decision_id.in_(decision_ids),
            events.c.type.in_(EVIDENCE_EVENT_TYPES),
        )
    )
    issues_by_decision: dict[UUID, set[str]] = {}
    all_issues: set[str] = set()
    for event_row in event_rows:
        if event_row.decision_id is None:
            continue
        payload = event_row.payload or {}
        for entry in payload.get("evidence") or []:
            if not isinstance(entry, dict):
                continue
            ref = entry.get("ref")
            if isinstance(ref, str) and ref.startswith(ISSUE_PREFIX):
                issues_by_decision.setdefault(event_row.decision_id, set()).add(ref)
                all_issues.add(ref)
    if not all_issues:
        return []
    link_rows = await conn.execute(
        select(link_map.c.from_ref, link_map.c.to_ref).where(
            link_map.c.tenant_id == tenant_id,
            link_map.c.board_id == board_id,
            link_map.c.relation.in_(CODE_RELATIONS),
            link_map.c.from_ref.in_(all_issues),
        )
    )
    code_by_issue: dict[str, set[str]] = {}
    pr_ids: set[str] = set()
    commit_hashes: set[str] = set()
    for link_row in link_rows:
        to_ref = str(link_row.to_ref)
        if to_ref.startswith(PR_PREFIX):
            pr_ids.add(to_ref.removeprefix(PR_PREFIX))
        elif to_ref.startswith(COMMIT_PREFIX):
            commit_hashes.add(to_ref.removeprefix(COMMIT_PREFIX))
        else:
            continue
        code_by_issue.setdefault(str(link_row.from_ref), set()).add(to_ref)
    conditions = []
    if pr_ids:
        conditions.append(
            and_(raw_events.c.kind == "pull_request", raw_events.c.external_id.in_(pr_ids))
        )
    if commit_hashes:
        conditions.append(
            and_(raw_events.c.kind == "commit", raw_events.c.external_id.in_(commit_hashes))
        )
    if not conditions:
        return []
    raw_rows = await conn.execute(
        select(raw_events.c.kind, raw_events.c.external_id, raw_events.c.occurred_at).where(
            raw_events.c.tenant_id == tenant_id,
            raw_events.c.board_id == board_id,
            raw_events.c.source == "bitbucket",
            or_(*conditions),
        )
    )
    dates_by_ref: dict[str, datetime] = {}
    for raw_row in raw_rows:
        prefix = PR_PREFIX if raw_row.kind == "pull_request" else COMMIT_PREFIX
        ref = f"{prefix}{raw_row.external_id}"
        previous = dates_by_ref.get(ref)
        if previous is None or raw_row.occurred_at < previous:
            dates_by_ref[ref] = raw_row.occurred_at
    if not dates_by_ref:
        return []
    facts: list[FirstContact] = []
    for decision_id in decision_ids:
        matched: set[str] = set()
        for issue_ref in issues_by_decision.get(decision_id, ()):
            for code_ref in code_by_issue.get(issue_ref, ()):
                if code_ref in dates_by_ref:
                    matched.add(code_ref)
        if not matched:
            continue
        earliest = min(dates_by_ref[ref] for ref in matched)
        refs = sorted(ref for ref in matched if dates_by_ref[ref] == earliest)
        facts.append(FirstContact(decision_id=decision_id, date=earliest, refs=refs))
    return facts


CLASSIFIER_EVENT_TYPES = ("transition_proposed", "evidence_added")
SHORT_HASH_LENGTH = 7


def _payload_text(payload: Mapping[str, Any], key: str) -> str | None:
    value = payload.get(key)
    return value if isinstance(value, str) else None


def _html_url(payload: Mapping[str, Any]) -> str | None:
    links = payload.get("links")
    if not isinstance(links, Mapping):
        return None
    html = links.get("html")
    if not isinstance(html, Mapping):
        return None
    return _payload_text(html, "href")


def _title(kind: str, payload: Mapping[str, Any]) -> str | None:
    if kind == "pull_request":
        return _payload_text(payload, "title")
    lines = (_payload_text(payload, "message") or "").strip().splitlines()
    return lines[0].strip() or None if lines else None


def _decision_issues(
    decision_events: Sequence[Mapping[str, Any]],
) -> dict[str, tuple[str | None, set[str]]]:
    issues: dict[str, tuple[str | None, set[str]]] = {}
    for event in decision_events:
        event_type = event.get("type")
        if event_type not in EVIDENCE_EVENT_TYPES:
            continue
        payload = event.get("payload") or {}
        for entry in payload.get("evidence") or []:
            if not isinstance(entry, Mapping):
                continue
            ref = entry.get("ref")
            if not isinstance(ref, str) or not ref.startswith(ISSUE_PREFIX):
                continue
            url, types = issues.get(ref, (None, set()))
            entry_url = entry.get("url")
            if url is None and isinstance(entry_url, str):
                url = entry_url
            types.add(str(event_type))
            issues[ref] = (url, types)
    return issues


async def describe(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    *,
    fact_payload: Mapping[str, Any],
    decision_origin: str,
    decision_events: Sequence[Mapping[str, Any]],
) -> dict[str, Any] | None:
    refs = sorted(ref for ref in fact_payload.get("refs") or [] if isinstance(ref, str))
    raw_date = fact_payload.get("date")
    if not refs or not isinstance(raw_date, str):
        return None
    date = datetime.fromisoformat(raw_date)
    code_ref = refs[0]
    if code_ref.startswith(PR_PREFIX):
        kind = "pull_request"
        external_id = code_ref.removeprefix(PR_PREFIX)
        display_ref = f"PR #{external_id}"
    else:
        kind = "commit"
        external_id = code_ref.removeprefix(COMMIT_PREFIX)
        display_ref = external_id[:SHORT_HASH_LENGTH]
    raw_payload = (
        await conn.execute(
            select(raw_events.c.payload)
            .where(
                raw_events.c.tenant_id == tenant_id,
                raw_events.c.board_id == board_id,
                raw_events.c.source == "bitbucket",
                raw_events.c.kind == kind,
                raw_events.c.external_id == external_id,
            )
            .order_by(raw_events.c.occurred_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    code_payload: Mapping[str, Any] = raw_payload if isinstance(raw_payload, Mapping) else {}
    issues = _decision_issues(decision_events)
    linked = sorted(
        str(row.from_ref)
        for row in await conn.execute(
            select(link_map.c.from_ref).where(
                link_map.c.tenant_id == tenant_id,
                link_map.c.board_id == board_id,
                link_map.c.relation.in_(CODE_RELATIONS),
                link_map.c.to_ref == code_ref,
                link_map.c.from_ref.in_(list(issues)),
            )
        )
    )
    issue_ref = linked[0] if linked else (sorted(issues)[0] if issues else None)
    issue: dict[str, Any] | None = None
    issue_link: str | None = None
    if issue_ref is not None:
        issue_url, types = issues.get(issue_ref, (None, set()))
        issue = {"key": issue_ref.removeprefix(ISSUE_PREFIX), "url": issue_url}
        issue_link = "classifier" if types & set(CLASSIFIER_EVENT_TYPES) else "attached"
    time_zero = (
        await conn.execute(
            select(boards.c.time_zero).where(
                boards.c.tenant_id == tenant_id, boards.c.id == board_id
            )
        )
    ).scalar_one_or_none()
    days_after_spec = (date - time_zero).days if time_zero is not None else None
    return {
        "date": date,
        "days_after_spec": days_after_spec,
        "born_in_work": decision_origin == "emerged",
        "kind": kind,
        "ref": display_ref,
        "title": _title(kind, code_payload),
        "url": _html_url(code_payload),
        "issue": issue,
        "issue_link": issue_link,
    }
