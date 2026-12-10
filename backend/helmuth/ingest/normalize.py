import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

MAX_TEXT = 1200
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


@dataclass
class NormalizedEvent:
    raw_id: UUID
    source: str
    kind: str
    object_ref: str
    occurred_at: datetime
    text: str
    url: str | None = None
    author: str | None = None
    status: str | None = None
    status_category: str | None = None
    resolution: str | None = None
    labels: list[str] = field(default_factory=list)


def truncate(text: str, limit: int = MAX_TEXT) -> str:
    cleaned = text.strip()
    if len(cleaned) <= limit:
        return cleaned
    head = cleaned[:limit]
    ends = [match.end() for match in SENTENCE_END.finditer(head)]
    return head[: ends[-1]] if ends else head


def status_line(issue: dict[str, Any]) -> str:
    status = issue.get("status") or "unknown"
    resolution = issue.get("resolution")
    line = f"Status: {status} ({resolution})" if resolution else f"Status: {status}"
    labels = issue.get("labels") or []
    if labels:
        line += f". Labels: {', '.join(labels)}"
    return line


def _change_text(items: list[dict[str, Any]]) -> str:
    parts = []
    for item in items:
        before = item.get("fromString") or "none"
        after = item.get("toString") or "none"
        parts.append(f"{item.get('field')}: {before} → {after}")
    return "; ".join(parts)


def normalize_jira(
    raw_id: UUID, kind: str, occurred_at: datetime, payload: dict[str, Any]
) -> NormalizedEvent:
    issue = payload.get("issue") or {}
    key = str(issue.get("key") or "")
    summary = str(issue.get("summary") or "")
    if kind == "issue":
        body = f"Issue {key} created: {summary}\n{payload.get('description') or ''}"
    elif kind == "comment":
        body = f"Comment on issue {key} ({summary}): {payload.get('body') or ''}"
    else:
        body = f"Issue {key} ({summary}) changed: {_change_text(payload.get('items') or [])}"
    return NormalizedEvent(
        raw_id=raw_id,
        source="jira",
        kind=kind,
        object_ref=f"jira:issue:{key}",
        occurred_at=occurred_at,
        text=truncate(body),
        url=issue.get("url"),
        author=payload.get("author"),
        status=issue.get("status"),
        status_category=issue.get("status_category"),
        resolution=issue.get("resolution"),
        labels=list(issue.get("labels") or []),
    )


def normalize_confluence(
    raw_id: UUID, occurred_at: datetime, payload: dict[str, Any]
) -> NormalizedEvent:
    page_id = str(payload.get("page_id") or "")
    added = payload.get("added") or []
    body = (
        f"Page '{payload.get('title') or page_id}' version {payload.get('version')} published, "
        "new or changed paragraphs:\n" + "\n".join(str(block) for block in added)
    )
    return NormalizedEvent(
        raw_id=raw_id,
        source="confluence",
        kind="page_version",
        object_ref=f"confluence:page:{page_id}",
        occurred_at=occurred_at,
        text=truncate(body),
        url=payload.get("url"),
        author=payload.get("author"),
    )


def bitbucket_ref(kind: str, payload: dict[str, Any]) -> str:
    if kind == "pull_request":
        return f"bitbucket:pr:{payload.get('id')}"
    if kind == "pr_comment":
        return f"bitbucket:pr:{payload.get('pr')}"
    if kind == "commit":
        return f"bitbucket:commit:{payload.get('hash')}"
    return f"bitbucket:commit:{payload.get('commit')}"


def normalize_bitbucket(
    raw_id: UUID, kind: str, occurred_at: datetime, payload: dict[str, Any]
) -> NormalizedEvent:
    if kind == "pull_request":
        body = (
            f"Pull request #{payload.get('id')} ({payload.get('state')}): {payload.get('title')}\n"
            f"{payload.get('description') or ''}"
        )
    elif kind == "pr_comment":
        body = f"Comment on pull request #{payload.get('pr')}: {payload.get('body') or ''}"
    elif kind == "commit":
        short = str(payload.get("hash") or "")[:10]
        body = f"Commit {short}: {payload.get('message') or ''}"
    else:
        body = f"Dependency or configuration change. {payload.get('summary') or ''}"
    return NormalizedEvent(
        raw_id=raw_id,
        source="bitbucket",
        kind=kind,
        object_ref=bitbucket_ref(kind, payload),
        occurred_at=occurred_at,
        text=truncate(body),
        url=payload.get("url"),
        author=payload.get("author"),
        status=payload.get("state") if kind == "pull_request" else None,
    )


def normalize(
    raw_id: UUID, source: str, kind: str, occurred_at: datetime, payload: dict[str, Any]
) -> NormalizedEvent:
    if source == "confluence":
        return normalize_confluence(raw_id, occurred_at, payload)
    if source == "bitbucket":
        return normalize_bitbucket(raw_id, kind, occurred_at, payload)
    return normalize_jira(raw_id, kind, occurred_at, payload)
