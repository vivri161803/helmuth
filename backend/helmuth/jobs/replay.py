import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.config import get_settings
from helmuth.crypto import decrypt_token
from helmuth.db.engine import connect
from helmuth.db.tables import (
    account_refs,
    boards,
    decisions,
    events,
    ingest_cursors,
    link_map,
    raw_events,
    spec_documents,
    tenants,
    tiles,
)
from helmuth.domain import aggregation
from helmuth.domain.models import (
    Decision,
    DecisionCreated,
    DecisionState,
    Evidence,
    EvidenceAdded,
    EvidenceAttached,
    Fact,
    TransitionProposed,
    TransitionReviewed,
)
from helmuth.ingest import bitbucket, confluence, diff_summary, payload_links, storage, twg
from helmuth.ingest.adf import adf_to_text
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.ingest.grouping import Change, group
from helmuth.ingest.jira import JiraReader
from helmuth.ingest.markers import MARKER_KEY, is_generated
from helmuth.ingest.normalize import NormalizedEvent, normalize, status_line, truncate
from helmuth.jobs import queue
from helmuth.jobs.registry import JobFailed, JobRun, job_handler
from helmuth.models import budget, embeddings
from helmuth.pipeline import (
    classify,
    commitment,
    extraction,
    first_contact,
    retrieval,
    tile_assign,
)
from helmuth.services import personal_data

logger = logging.getLogger(__name__)

JIRA = "jira"
BITBUCKET = "bitbucket"
CONFLUENCE = "confluence"
VERSION_DATES_PROPERTY = "helmuth.demo_version_dates"
UNREADABLE_PAGE = (403, 404)
JIRA_PROGRESS = 15
BITBUCKET_PROGRESS = 25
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


async def _cursor(
    conn: AsyncConnection, run: JobRun, board: dict[str, Any], source: str = JIRA
) -> datetime:
    stored = (
        await conn.execute(
            select(ingest_cursors.c.last_source_updated_at).where(
                ingest_cursors.c.board_id == board["id"],
                ingest_cursors.c.tenant_id == run.tenant_id,
                ingest_cursors.c.source == source,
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


@dataclass
class Downloaded:
    rows: list[dict[str, Any]] = field(default_factory=list)
    edges: list[tuple[str, str, str, datetime]] = field(default_factory=list)
    accounts: set[str] = field(default_factory=set)
    cursors: dict[str, datetime] = field(default_factory=dict)
    issue_ids: dict[str, str] = field(default_factory=dict)


def _raw_row(
    run: JobRun,
    board: dict[str, Any],
    source: str,
    kind: str,
    external_id: str,
    version: str,
    at: datetime,
    payload: dict[str, Any],
) -> dict[str, Any]:
    return {
        "tenant_id": run.tenant_id,
        "board_id": board["id"],
        "source": source,
        "kind": kind,
        "external_id": external_id,
        "version": version,
        "occurred_at": at,
        "payload": payload,
    }


async def _download_jira(
    run: JobRun, board: dict[str, Any], reader: JiraReader, site_url: str | None, out: Downloaded
) -> None:
    async with connect(run.engine) as conn:
        cursor = await _cursor(conn, run, board, JIRA)
    download = JiraDownload(run, board, reader, site_url)
    since = (cursor - CURSOR_OVERLAP).astimezone(UTC).strftime("%Y-%m-%d %H:%M")
    issues = await reader.search_updated(
        board["jira_project_key"], since, [*DEMO_PROPERTIES, MARKER_KEY]
    )
    latest = cursor
    for index, issue in enumerate(issues, start=1):
        found = await download.issue_rows(issue)
        if issue.get("id"):
            out.issue_ids[str(issue["key"])] = str(issue["id"])
        out.rows.extend(found.rows)
        out.accounts |= found.accounts
        if found.updated and found.updated > latest:
            latest = found.updated
        for page_id in await reader.remote_page_ids(str(issue["key"]), site_url):
            out.edges.append(
                (
                    f"jira:issue:{issue['key']}",
                    f"confluence:page:{page_id}",
                    "issue_page",
                    found.updated or datetime.now(UTC),
                )
            )
        await run.report(progress=JIRA_PROGRESS * index // max(len(issues), 1))
    out.cursors[JIRA] = latest


def _bitbucket_time(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


async def _download_bitbucket(
    run: JobRun, board: dict[str, Any], token: str, out: Downloaded
) -> None:
    workspace, slug = board["repo_workspace"], board["repo_slug"]
    project_key = board["jira_project_key"]
    activity = bitbucket.RepositoryActivity(workspace, slug, token)
    async with connect(run.engine) as conn:
        cursor = await _cursor(conn, run, board, BITBUCKET)
    since = cursor - CURSOR_OVERLAP
    latest = cursor
    for pr in await activity.pull_requests(since.isoformat()):
        pr_id = str(pr["id"])
        title = pr.get("title") or ""
        description, demo_date = payload_links.split_demo_date(pr.get("description"))
        updated = _bitbucket_time(pr.get("updated_on"))
        created = _bitbucket_time(pr.get("created_on")) or updated or datetime.now(UTC)
        if updated and updated > latest:
            latest = updated
        branch = ((pr.get("source") or {}).get("branch") or {}).get("name") or ""
        author = pr.get("author") or {}
        if author.get("account_id"):
            out.accounts.add(str(author["account_id"]))
        out.rows.append(
            _raw_row(
                run,
                board,
                BITBUCKET,
                "pull_request",
                pr_id,
                str(pr.get("updated_on") or created.isoformat()),
                _bitbucket_time(demo_date) or updated or created,
                {
                    "id": pr_id,
                    "title": title,
                    "description": description,
                    "state": pr.get("state"),
                    "branch": branch,
                    "merge_commit": (pr.get("merge_commit") or {}).get("hash"),
                    "url": ((pr.get("links") or {}).get("html") or {}).get("href"),
                    "author": author.get("display_name"),
                },
            )
        )
        for key in payload_links.issue_keys(project_key, [title, branch]):
            out.edges.append((f"jira:issue:{key}", f"bitbucket:pr:{pr_id}", "issue_pr", created))
        merge_commit = (pr.get("merge_commit") or {}).get("hash")
        if merge_commit:
            out.edges.append(
                (f"bitbucket:pr:{pr_id}", f"bitbucket:commit:{merge_commit}", "pr_commit", created)
            )
        for comment in await activity.pull_request_comments(pr_id):
            text, comment_date = payload_links.split_demo_date(
                (comment.get("content") or {}).get("raw")
            )
            comment_at = _bitbucket_time(comment.get("created_on")) or created
            user = comment.get("user") or {}
            if user.get("account_id"):
                out.accounts.add(str(user["account_id"]))
            out.rows.append(
                _raw_row(
                    run,
                    board,
                    BITBUCKET,
                    "pr_comment",
                    f"{pr_id}:{comment.get('id')}",
                    str(comment.get("updated_on") or comment.get("created_on")),
                    _bitbucket_time(comment_date) or comment_at,
                    {
                        "pr": pr_id,
                        "id": str(comment.get("id")),
                        "body": text,
                        "author": user.get("display_name"),
                    },
                )
            )
    for commit in await activity.commits_since(since):
        sha = str(commit["hash"])
        message, demo_date = payload_links.split_demo_date(commit.get("message"))
        at = _bitbucket_time(commit.get("date")) or datetime.now(UTC)
        if at > latest:
            latest = at
        occurred = _bitbucket_time(demo_date) or at
        user = ((commit.get("author") or {}).get("user")) or {}
        if user.get("account_id"):
            out.accounts.add(str(user["account_id"]))
        out.rows.append(
            _raw_row(
                run,
                board,
                BITBUCKET,
                "commit",
                sha,
                sha,
                occurred,
                {
                    "hash": sha,
                    "message": message,
                    "author": user.get("display_name"),
                    "url": ((commit.get("links") or {}).get("html") or {}).get("href")
                    or f"https://bitbucket.org/{workspace}/{slug}/commits/{sha}",
                },
            )
        )
        for key in payload_links.issue_keys(project_key, [message]):
            out.edges.append(
                (f"jira:issue:{key}", f"bitbucket:commit:{sha}", "issue_commit", occurred)
            )
        for path in await activity.changed_paths(sha):
            if not diff_summary.is_tracked_file(path):
                continue
            diff = await activity.file_diff(sha, path)
            out.rows.append(
                _raw_row(
                    run,
                    board,
                    BITBUCKET,
                    "dependency_diff",
                    f"{sha}:{path}",
                    sha,
                    occurred,
                    {
                        "commit": sha,
                        "path": path,
                        "diff": diff,
                        "summary": diff_summary.summarize(path, diff),
                    },
                )
            )
    out.cursors[BITBUCKET] = latest


async def _confluence_perimeter(
    run: JobRun, board: dict[str, Any], extra_edges: list[tuple[str, str, str, datetime]]
) -> list[str]:
    async with connect(run.engine) as conn:
        linked = {
            row.to_ref
            for row in await conn.execute(
                select(link_map.c.to_ref).where(
                    link_map.c.tenant_id == run.tenant_id,
                    link_map.c.board_id == board["id"],
                    link_map.c.relation == "issue_page",
                )
            )
        }
        sources = [
            row.sources
            for row in await conn.execute(
                select(tiles.c.sources).where(
                    tiles.c.tenant_id == run.tenant_id,
                    tiles.c.board_id == board["id"],
                    tiles.c.deleted_at.is_(None),
                )
            )
        ]
        excluded = {
            str(row.ref)
            for row in await conn.execute(
                select(spec_documents.c.ref).where(
                    spec_documents.c.tenant_id == run.tenant_id,
                    spec_documents.c.board_id == board["id"],
                    spec_documents.c.kind == "confluence",
                )
            )
        }
    linked |= {to_ref for _, to_ref, relation, _ in extra_edges if relation == "issue_page"}
    pages = [ref.rsplit(":", 1)[-1] for ref in linked if ref.startswith("confluence:page:")]
    for tile_sources in sources:
        pages.extend(str(page) for page in (tile_sources or {}).get("confluence_pages") or [])
    ordered = list(dict.fromkeys(page for page in pages if page and page not in excluded))
    return ordered


async def _known_versions(run: JobRun, board: dict[str, Any], page_id: str) -> dict[int, list[str]]:
    async with connect(run.engine) as conn:
        rows = await conn.execute(
            select(raw_events.c.version, raw_events.c.payload).where(
                raw_events.c.tenant_id == run.tenant_id,
                raw_events.c.board_id == board["id"],
                raw_events.c.source == CONFLUENCE,
                raw_events.c.kind == "page_version",
                raw_events.c.external_id == page_id,
            )
        )
        return {int(row.version): list((row.payload or {}).get("blocks") or []) for row in rows}


async def _download_page(
    run: JobRun,
    board: dict[str, Any],
    cloud_id: str,
    token: str,
    site_url: str | None,
    page_id: str,
) -> list[dict[str, Any]]:
    client = confluence.ConfluenceClient(cloud_id, token)
    known = await _known_versions(run, board, page_id)
    versions = await confluence.page_versions(cloud_id, page_id, token)
    missing = [int(v["number"]) for v in versions if int(v.get("number") or 0) not in known]
    if not missing:
        return []
    simulated = await client.get_property(page_id, VERSION_DATES_PROPERTY) or []
    blocks_by_version = dict(known)
    rows: list[dict[str, Any]] = []
    for number in sorted(missing):
        page = await confluence.page_at_version(cloud_id, page_id, number, token)
        blocks = storage.storage_blocks(page.storage_html)
        blocks_by_version[number] = blocks
        previous = blocks_by_version.get(number - 1)
        if previous is None and number > 1:
            earlier = await confluence.page_at_version(cloud_id, page_id, number - 1, token)
            previous = storage.storage_blocks(earlier.storage_html)
            blocks_by_version[number - 1] = previous
        simulated_at = (
            _parse_jira_time(str(simulated[number - 1]))
            if isinstance(simulated, list) and len(simulated) >= number
            else None
        )
        url = (
            f"{site_url}/wiki/pages/viewpage.action?pageId={page_id}&pageVersion={number}"
            if site_url
            else None
        )
        rows.append(
            _raw_row(
                run,
                board,
                CONFLUENCE,
                "page_version",
                page_id,
                str(number),
                simulated_at or page.version_date or datetime.now(UTC),
                {
                    "page_id": page_id,
                    "title": page.title,
                    "version": number,
                    "blocks": blocks,
                    "added": storage.added_blocks(previous or [], blocks),
                    "url": url,
                },
            )
        )
    return rows


async def _download_confluence(
    run: JobRun,
    board: dict[str, Any],
    cloud_id: str,
    token: str,
    site_url: str | None,
    out: Downloaded,
) -> None:
    for page_id in await _confluence_perimeter(run, board, out.edges):
        try:
            out.rows.extend(await _download_page(run, board, cloud_id, token, site_url, page_id))
        except AtlassianError as error:
            if error.status not in UNREADABLE_PAGE:
                raise


async def _save_downloaded(
    run: JobRun, board: dict[str, Any], out: Downloaded, source: str = "payload"
) -> None:
    now = datetime.now(UTC)
    async with connect(run.engine) as conn:
        if out.rows:
            await conn.execute(insert(raw_events).on_conflict_do_nothing(), out.rows)
        for from_ref, to_ref, relation, observed in out.edges:
            edge = insert(link_map).values(
                tenant_id=run.tenant_id,
                board_id=board["id"],
                from_ref=from_ref,
                to_ref=to_ref,
                relation=relation,
                source=source,
                observed_at=observed,
            )
            await conn.execute(
                edge.on_conflict_do_update(
                    index_elements=[
                        link_map.c.board_id,
                        link_map.c.from_ref,
                        link_map.c.to_ref,
                        link_map.c.relation,
                    ],
                    set_={
                        "observed_at": func.greatest(
                            link_map.c.observed_at, edge.excluded.observed_at
                        )
                    },
                )
            )
        for account in sorted(out.accounts):
            statement = insert(account_refs).values(
                tenant_id=run.tenant_id, account_id=account, last_seen_at=now
            )
            await conn.execute(
                statement.on_conflict_do_update(
                    index_elements=[account_refs.c.tenant_id, account_refs.c.account_id],
                    set_={"last_seen_at": statement.excluded.last_seen_at},
                )
            )


async def _save_cursors(run: JobRun, board: dict[str, Any], cursors: dict[str, datetime]) -> None:
    async with connect(run.engine) as conn:
        for source, moment in cursors.items():
            cursor_row = insert(ingest_cursors).values(
                tenant_id=run.tenant_id,
                board_id=board["id"],
                source=source,
                last_source_updated_at=moment,
            )
            await conn.execute(
                cursor_row.on_conflict_do_update(
                    index_elements=[ingest_cursors.c.board_id, ingest_cursors.c.source],
                    set_={"last_source_updated_at": cursor_row.excluded.last_source_updated_at},
                )
            )


async def _report_personal_data(run: JobRun) -> None:
    user_token = run.tokens.get("user")
    if not user_token or not await personal_data.is_due(run.engine, run.tenant_id):
        return
    try:
        await personal_data.report(run.engine, run.tenant_id, user_token)
    except (AtlassianError, AtlassianTokenRejected) as error:
        logger.warning("personal data reporting failed: %s", type(error).__name__)


async def _repository_uuid(board: dict[str, Any]) -> str | None:
    if not board["repo_token_encrypted"] or not board["repo_workspace"] or not board["repo_slug"]:
        return None
    try:
        activity = bitbucket.RepositoryActivity(
            board["repo_workspace"],
            board["repo_slug"],
            decrypt_token(board["repo_token_encrypted"]),
        )
        return await activity.uuid()
    except Exception as error:
        logger.warning("Repository identifier not read: %s", type(error).__name__)
        return None


async def _graph_links(
    run: JobRun, board: dict[str, Any], cloud_id: str, issue_ids: dict[str, str]
) -> Downloaded:
    found = Downloaded()
    token = run.tokens.get("user") or run.tokens.get("system")
    if not token or board["is_demo"]:
        return found
    graph = twg.Graph(
        token,
        cloud_id,
        board["repo_workspace"],
        board["repo_slug"],
        repository_uuid=await _repository_uuid(board),
    )
    repository_url = (
        f"https://bitbucket.org/{board['repo_workspace']}/{board['repo_slug']}"
        if board["repo_workspace"] and board["repo_slug"]
        else ""
    )
    calls: list[Callable[[], Awaitable[list[twg.Edge]]]] = [
        lambda: twg.repo_pull_requests(graph, repository_url),
        lambda: twg.pr_issues(graph, issue_ids),
        lambda: twg.issue_dev_links(graph, issue_ids),
        lambda: twg.issue_pages(graph, issue_ids),
        lambda: twg.issue_people(graph, issue_ids),
    ]
    for call in calls:
        try:
            edges = await call()
        except Exception as error:
            logger.warning(
                "Teamwork Graph links skipped: %s %s", type(error).__name__, str(error)[:300]
            )
            continue
        found.edges.extend(edge for edge in edges if edge not in found.edges)
    return found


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
    cloud_id = cloud_id_from_api_base_url(tenant.api_base_url)
    reader = JiraReader(cloud_id, token)
    out = Downloaded()
    try:
        await _download_jira(run, board, reader, tenant.site_url, out)
        repo_token = (
            decrypt_token(board["repo_token_encrypted"]) if board["repo_token_encrypted"] else None
        )
        if not board["is_demo"] and repo_token and board["repo_workspace"] and board["repo_slug"]:
            await _download_bitbucket(run, board, repo_token, out)
        await run.report(progress=BITBUCKET_PROGRESS)
        await _save_downloaded(run, board, out)
        await _save_downloaded(
            run, board, await _graph_links(run, board, cloud_id, out.issue_ids), source="twg"
        )
        pages = Downloaded()
        await _download_confluence(run, board, cloud_id, token, tenant.site_url, pages)
        await _save_downloaded(run, board, pages)
    except AtlassianTokenRejected as error:
        raise JobFailed("token_expired") from error
    except AtlassianError as error:
        raise JobFailed("upstream_error") from error
    except bitbucket.RepositoryAccessDenied as error:
        raise JobFailed("invalid_repo_token") from error
    except bitbucket.BitbucketUnavailable as error:
        raise JobFailed("upstream_error") from error
    await _save_cursors(run, board, out.cursors)
    await _report_personal_data(run)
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
            if snapshot.get("pr_state"):
                lines.append(f"Pull request {ref.rsplit(':', 1)[-1]} now: {snapshot['pr_state']}")
            else:
                lines.append(f"{snapshot.get('key') or ref} now. {status_line(snapshot)}")
    committed = any(
        commitment.issue_committed(snapshot.get("status_category"))
        or commitment.pull_request_committed(snapshot.get("pr_state"))
        for snapshot in involved.values()
    ) or any(event.kind == "page_version" for event in change.events)
    return PreparedChange(
        change=change, text="\n".join(lines), committed=committed, snapshots=involved
    )


def _evidence_origin(
    prepared: PreparedChange,
) -> tuple[Literal["jira", "confluence", "bitbucket"], str, str | None]:
    first = prepared.change.events[0]
    snapshot = prepared.snapshots.get(first.object_ref) or {}
    source: Literal["jira", "confluence", "bitbucket"]
    if first.source == "confluence":
        source = "confluence"
    elif first.source == "bitbucket":
        source = "bitbucket"
    else:
        source = "jira"
    return source, first.object_ref, snapshot.get("url") or first.url


def _evidence(prepared: PreparedChange, verdict: classify.RelationVerdict) -> Evidence:
    source, ref, url = _evidence_origin(prepared)
    return Evidence(
        source=source,
        ref=ref,
        url=url,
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


@dataclass
class EmergedDecision:
    statement: str
    quote: str | None
    entities: list[str]
    vector: list[float]
    tile_id: UUID | None
    evidence: Evidence
    rationale: str
    confidence: float


@dataclass
class ChangeFindings:
    updates: dict[UUID, Finding]
    emerged: list[EmergedDecision]


def _emerged_evidence(prepared: PreparedChange, confidence: float) -> Evidence:
    source, ref, url = _evidence_origin(prepared)
    return Evidence(
        source=source,
        ref=ref,
        url=url,
        excerpt=truncate(prepared.text, EXCERPT_LENGTH),
        occurred_at=prepared.change.last_at,
        nli="entail",
        adds_detail=False,
        proposes_alternative=False,
        committed=True,
        confidence=confidence,
        raw_event_ids=prepared.raw_ids,
    )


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


async def tile_targets(conn: AsyncConnection, run: JobRun) -> list[tile_assign.TileTarget]:
    tile_rows = (
        await conn.execute(
            select(tiles).where(
                tiles.c.board_id == run.board_id,
                tiles.c.tenant_id == run.tenant_id,
                tiles.c.deleted_at.is_(None),
            )
        )
    ).mappings()
    return [
        tile_assign.TileTarget(id=row["id"], text=tile_assign.tile_text(dict(row)))
        for row in tile_rows
    ]


async def choose_tile(
    targets: list[tile_assign.TileTarget],
    statement: str,
    statement_vector: list[float] | None = None,
) -> UUID | None:
    if not targets:
        return None
    if statement_vector is None:
        vectors = await embeddings.embed([target.text for target in targets] + [statement])
        tile_vectors, vec = vectors[:-1], vectors[-1]
    else:
        tile_vectors = await embeddings.embed([target.text for target in targets])
        vec = statement_vector
    return await tile_assign.assign(statement, vec, targets, tile_vectors)


async def _new_tile(
    conn: AsyncConnection, run: JobRun, decision: Decision, statement: str
) -> UUID | None:
    targets = await tile_targets(conn, run)
    chosen = await choose_tile(targets, statement)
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


async def _findings(run: JobRun, prepared: PreparedChange) -> ChangeFindings:
    await budget.check_current()
    extracted = await extraction.extract_from_change(prepared.text)
    best: dict[UUID, Finding] = {}
    emerged: list[EmergedDecision] = []
    threshold = get_settings().new_decision_threshold
    for item in extracted:
        vector = (await embeddings.embed([item.statement]))[0]
        async with connect(run.engine) as conn:
            assert run.board_id is not None
            found = await retrieval.candidates(conn, run.tenant_id, run.board_id, vector)
        best_similarity = max((candidate.similarity for candidate in found), default=0.0)
        related = False
        for candidate, verdict in await classify.classify(item.statement, found, prepared.text):
            if verdict.nli == "neutral":
                continue
            related = True
            finding = Finding(evidence=_evidence(prepared, verdict), verdict=verdict)
            current = best.get(candidate.decision_id)
            if current is None or verdict.confidence > current.verdict.confidence:
                best[candidate.decision_id] = finding
        if related or best_similarity >= threshold or not prepared.committed:
            continue
        confirmation = await classify.confirm_new_decision(item.statement, found, prepared.text)
        if not confirmation.adopted:
            continue
        async with connect(run.engine) as conn:
            targets = await tile_targets(conn, run)
        tile_id = await choose_tile(targets, item.statement, vector)
        emerged.append(
            EmergedDecision(
                statement=item.statement,
                quote=item.quote or None,
                entities=list(item.entities),
                vector=vector,
                tile_id=tile_id,
                evidence=_emerged_evidence(prepared, confirmation.confidence),
                rationale=confirmation.rationale,
                confidence=confirmation.confidence,
            )
        )
    return ChangeFindings(updates=best, emerged=emerged)


async def _write_change(run: JobRun, prepared: PreparedChange, findings: ChangeFindings) -> None:
    assert run.board_id is not None
    async with connect(run.engine) as conn:
        await conn.execute(
            select(boards.c.id)
            .where(boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id)
            .with_for_update()
        )
        for decision_id, finding in findings.updates.items():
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
        for item in findings.emerged:
            decision_id = uuid4()
            transition_id = uuid4()
            new_decision = Decision(
                id=decision_id,
                statement=item.statement,
                tile_id=item.tile_id,
                state=DecisionState.NEW,
                origin="emerged",
                quote=item.quote,
                entities=item.entities,
            )
            facts = [
                DecisionCreated(decision=new_decision),
                TransitionProposed(
                    transition_id=transition_id,
                    decision_id=decision_id,
                    from_state=None,
                    to_state=DecisionState.NEW,
                    relation="confirms",
                    evidence=[item.evidence],
                    confidence=item.confidence,
                    change_id=prepared.change.change_id,
                    rationale=item.rationale,
                ),
            ]
            await eventstore.append(
                conn,
                run.tenant_id,
                run.board_id,
                facts,
                SYSTEM_ACTOR,
                occurred_at=prepared.change.last_at,
            )
            await conn.execute(
                update(decisions)
                .where(decisions.c.id == decision_id, decisions.c.tenant_id == run.tenant_id)
                .values(embedding=[float(value) for value in item.vector])
            )
        await _mark_processed(conn, run, prepared.raw_ids)


async def _record_first_contacts(run: JobRun) -> None:
    assert run.board_id is not None
    async with connect(run.engine) as conn:
        await conn.execute(
            select(boards.c.id)
            .where(boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id)
            .with_for_update()
        )
        facts = await first_contact.compute(conn, run.tenant_id, run.board_id)
        if facts:
            await eventstore.append(conn, run.tenant_id, run.board_id, facts, SYSTEM_ACTOR)


async def _snapshots(conn: AsyncConnection, run: JobRun) -> dict[str, dict[str, Any]]:
    rows = await conn.execute(
        select(raw_events.c.source, raw_events.c.kind, raw_events.c.payload)
        .where(
            raw_events.c.tenant_id == run.tenant_id,
            raw_events.c.board_id == run.board_id,
            raw_events.c.source.in_((JIRA, BITBUCKET)),
        )
        .order_by(raw_events.c.created_at, raw_events.c.occurred_at)
    )
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        payload = row.payload or {}
        if row.source == BITBUCKET:
            if row.kind == "pull_request" and payload.get("id") is not None:
                latest[f"bitbucket:pr:{payload['id']}"] = {
                    "pr_state": payload.get("state"),
                    "url": payload.get("url"),
                }
            continue
        snapshot = payload.get("issue") or {}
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
                        raw_events.c.source,
                        raw_events.c.kind,
                        raw_events.c.occurred_at,
                        raw_events.c.payload,
                    )
                    .where(
                        raw_events.c.tenant_id == run.tenant_id,
                        raw_events.c.board_id == run.board_id,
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
            or (
                row["source"] == JIRA
                and str(((row["payload"] or {}).get("issue") or {}).get("key")) in generated
            )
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
        normalize(row["id"], row["source"], row["kind"], row["occurred_at"], row["payload"] or {})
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
    await _record_first_contacts(run)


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
