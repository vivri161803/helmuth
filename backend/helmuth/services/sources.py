import logging
import re
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Literal
from urllib.parse import parse_qs, unquote, urlparse

from pydantic import BaseModel
from sqlalchemy import select

from helmuth.api.errors import ApiError
from helmuth.crypto import decrypt_token
from helmuth.db.engine import connect
from helmuth.db.tables import boards, tenants
from helmuth.demo import repository as demo_repository
from helmuth.ingest import bitbucket
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
    confluence_base_url,
    jira_base_url,
    request_json,
)
from helmuth.ingest.jira import JiraClient
from helmuth.tenancy import RequestContext

logger = logging.getLogger(__name__)

BROWSE_PROJECT = "BROWSE_PROJECTS"

SourceGroup = Literal[
    "confluence_pages", "jira_epics", "jira_components", "jira_labels", "repo_paths"
]
SearchKind = Literal[
    "confluence_pages", "jira_epics", "jira_components", "jira_labels", "repo_paths", "link"
]

MAX_ITEMS = 10
MIN_QUERY = 2
SEARCH_ATTEMPTS = 1
LABEL_PAGE = 1000
LABEL_PAGES = 10
CONFLUENCE_PAGE = 250
CONFLUENCE_PAGES = 4
EPIC = "epic"
JIRA_KEY = re.compile(r"^[A-Z][A-Z0-9_]+-\d+$")
CONFLUENCE_PAGE_PATH = re.compile(r"/wiki/(?:spaces/[^/]+/)?pages/(\d+)")
BITBUCKET_HOST = "bitbucket.org"


class SourceItem(BaseModel):
    group: SourceGroup
    value: str
    label: str
    folder: bool = False


class SourceSearchResponse(BaseModel):
    items: list[SourceItem]


class _Target:
    def __init__(
        self,
        ctx: RequestContext,
        board: Mapping[str, Any],
        site_url: str | None,
        repo_token: str | None = None,
    ) -> None:
        self.ctx = ctx
        self.board = board
        self.site_url = site_url
        self.repo_token = repo_token

    @property
    def cloud_id(self) -> str:
        return self.ctx.invocation.cloud_id or cloud_id_from_api_base_url(
            self.ctx.invocation.api_base_url
        )

    @property
    def system_token(self) -> str:
        token = self.ctx.invocation.system_token
        if not token:
            raise ApiError(502, "upstream_error", "Atlassian access is not available")
        return token

    @property
    def project_key(self) -> str:
        return str(self.board["jira_project_key"])

    @property
    def site_host(self) -> str | None:
        if not self.site_url:
            return None
        site = self.site_url if "://" in self.site_url else f"https://{self.site_url}"
        return urlparse(site).hostname

    def repository(self) -> tuple[str, str, str]:
        workspace = self.board["repo_workspace"]
        slug = self.board["repo_slug"]
        encrypted = self.board["repo_token_encrypted"]
        if not workspace or not slug or not (encrypted or self.repo_token):
            raise ApiError(502, "upstream_error", "The repository is not connected")
        return str(workspace), str(slug), self.repo_token or decrypt_token(str(encrypted))

    async def jira(self, method: str, path: str, **options: Any) -> Any:
        url = f"{jira_base_url(self.cloud_id)}/rest/api/3{path}"
        return await request_json(
            method, url, self.system_token, attempts=SEARCH_ATTEMPTS, **options
        )

    async def confluence(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{confluence_base_url(self.cloud_id)}/wiki{path}"
        return await request_json(
            "GET", url, self.system_token, params=params, attempts=SEARCH_ATTEMPTS
        )


def _quoted(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _matching(names: list[str], text: str) -> list[str]:
    lowered = text.lower()
    return [name for name in names if lowered in name.lower()][:MAX_ITEMS]


async def _confluence_pages(target: _Target, text: str) -> list[SourceItem]:
    lowered = text.lower()
    titles: list[str] = []
    path: str | None = "/api/v2/pages"
    params: dict[str, Any] | None = {"limit": CONFLUENCE_PAGE, "sort": "-modified-date"}
    for _ in range(CONFLUENCE_PAGES):
        if path is None:
            break
        result = await target.confluence(path, params) or {}
        for row in result.get("results") or []:
            title = str(row.get("title") or "").strip()
            if title and lowered in title.lower() and title not in titles:
                titles.append(title)
        if len(titles) >= MAX_ITEMS:
            break
        next_link = (result.get("_links") or {}).get("next")
        path = next_link.split("/wiki", 1)[-1] if next_link else None
        params = None
    return [
        SourceItem(group="confluence_pages", value=title, label=title)
        for title in titles[:MAX_ITEMS]
    ]


async def _jira_epics(target: _Target, text: str) -> list[SourceItem]:
    scope = f'project = "{_quoted(target.project_key)}" AND issuetype = Epic'
    jql = (
        f'{scope} AND summary ~ "{_quoted(text)}*" ORDER BY updated DESC'
        if text
        else f"{scope} ORDER BY updated DESC"
    )
    body = {"jql": jql, "maxResults": MAX_ITEMS, "fields": ["summary", "issuetype"]}
    result = await target.jira("POST", "/search/jql", body=body) or {}
    items: list[SourceItem] = []
    for issue in result.get("issues") or []:
        key = str(issue.get("key") or "")
        if not key:
            continue
        summary = str((issue.get("fields") or {}).get("summary") or "")
        items.append(SourceItem(group="jira_epics", value=key, label=f"{key} {summary}".strip()))
    return items[:MAX_ITEMS]


async def _jira_components(target: _Target, text: str) -> list[SourceItem]:
    result = await target.jira("GET", f"/project/{target.project_key}/components") or []
    names = [str(row["name"]) for row in result if isinstance(row, dict) and row.get("name")]
    return [
        SourceItem(group="jira_components", value=name, label=name)
        for name in _matching(names, text)
    ]


async def _jira_labels(target: _Target, text: str) -> list[SourceItem]:
    names: list[str] = []
    for _ in range(LABEL_PAGES):
        params = {"maxResults": LABEL_PAGE, "startAt": len(names)}
        result = await target.jira("GET", "/label", params=params) or {}
        values = [str(name) for name in result.get("values") or [] if name]
        names.extend(values)
        if result.get("isLast", True) or not values:
            break
    return [
        SourceItem(group="jira_labels", value=name, label=name) for name in _matching(names, text)
    ]


def _path_item(entry: bitbucket.RepositoryPath) -> SourceItem:
    label = f"{entry.path}/" if entry.folder else entry.path
    return SourceItem(group="repo_paths", value=entry.path, label=label, folder=entry.folder)


async def _repo_paths(target: _Target, text: str, path: str) -> list[SourceItem]:
    try:
        bitbucket.safe_path(path)
    except bitbucket.UnsafePath as error:
        raise ApiError(
            422, "validation_error", "The folder is not a valid repository path", {"path": path}
        ) from error
    if target.board["is_demo"]:
        return [_path_item(entry) for entry in demo_repository.paths(text, path, MAX_ITEMS)]
    workspace, slug, token = target.repository()
    head = await bitbucket.repository_head(workspace, slug, token)
    if text:
        found = await bitbucket.search_paths(workspace, slug, head.commit, text, token, MAX_ITEMS)
    else:
        found = await bitbucket.list_paths(workspace, slug, head.commit, path, token, MAX_ITEMS)
    return [_path_item(entry) for entry in found]


async def _confluence_link(target: _Target, page_id: str) -> list[SourceItem]:
    try:
        page = await target.confluence(f"/api/v2/pages/{page_id}") or {}
    except AtlassianError as error:
        if error.status == 404:
            return []
        raise
    title = str(page.get("title") or "").strip()
    if not title:
        return []
    return [SourceItem(group="confluence_pages", value=title, label=title)]


async def _jira_link(target: _Target, key: str) -> list[SourceItem]:
    try:
        issue = (
            await target.jira("GET", f"/issue/{key}", params={"fields": "summary,issuetype"}) or {}
        )
    except AtlassianError as error:
        if error.status in (400, 404):
            return []
        raise
    fields = issue.get("fields") or {}
    summary = str(fields.get("summary") or "")
    kind = str((fields.get("issuetype") or {}).get("name") or "")
    label = f"{key} {summary}".strip()
    if kind and kind.lower() != EPIC:
        label = f"{label} ({kind})"
    return [SourceItem(group="jira_epics", value=key, label=label)]


def _issue_key(path: str, query: dict[str, list[str]]) -> str | None:
    candidates = [segment for segment in path.split("/") if segment]
    candidates += query.get("selectedIssue", []) + query.get("issueKey", [])
    for candidate in reversed(candidates):
        if JIRA_KEY.match(candidate.upper()):
            return candidate.upper()
    return None


async def _atlassian_link(
    target: _Target, path: str, query: dict[str, list[str]]
) -> list[SourceItem]:
    page = CONFLUENCE_PAGE_PATH.search(path)
    page_id = page.group(1) if page else next(iter(query.get("pageId", [])), None)
    if path.startswith("/wiki") and page_id and page_id.isdigit():
        return await _confluence_link(target, page_id)
    if path.startswith("/wiki"):
        return []
    key = _issue_key(path, query)
    if key is None or not key.startswith(f"{target.project_key.upper()}-"):
        return []
    return await _jira_link(target, key)


async def _bitbucket_link(target: _Target, path: str) -> list[SourceItem]:
    parts = path.split("/")
    segments = [unquote(part) for part in parts[1:]]
    if len(segments) < 4 or segments[2] != "src":
        return []
    workspace, slug, token = target.repository()
    if (segments[0].lower(), segments[1].lower()) != (workspace.lower(), slug.lower()):
        return []
    ref = segments[3]
    relative = "/".join(segment for segment in segments[4:] if segment)
    if not relative:
        return []
    try:
        bitbucket.safe_path(ref)
        bitbucket.safe_path(relative)
    except bitbucket.UnsafePath:
        return []
    folder = path.endswith("/") or await bitbucket.path_is_folder(
        workspace, slug, ref, relative, token
    )
    entry = bitbucket.RepositoryPath(path=relative, folder=folder)
    return [_path_item(entry)]


async def _link(target: _Target, text: str) -> list[SourceItem]:
    parsed = urlparse(text.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return []
    host = parsed.hostname.lower()
    if host == BITBUCKET_HOST:
        return await _bitbucket_link(target, parsed.path)
    if target.site_host and host == target.site_host.lower():
        return await _atlassian_link(target, parsed.path, parse_qs(parsed.query))
    return []


async def _stored_site(conn: Any, ctx: RequestContext) -> str | None:
    site: str | None = (
        await conn.execute(select(tenants.c.site_url).where(tenants.c.id == ctx.tenant_id))
    ).scalar_one_or_none()
    return ctx.invocation.site_url or site


async def _load_target(ctx: RequestContext) -> _Target:
    async with connect(ctx.engine) as conn:
        board = (
            (await conn.execute(select(boards).where(boards.c.tenant_id == ctx.tenant_id)))
            .mappings()
            .first()
        )
        if board is None:
            raise ApiError(404, "no_board", "There is no board yet")
        site = await _stored_site(conn, ctx)
    return _Target(ctx, dict(board), site)


async def _setup_target(
    ctx: RequestContext, jira_project_key: str, repository_url: str, token: str
) -> _Target:
    user_token = ctx.invocation.user_token
    if not user_token:
        raise ApiError(403, "forbidden", "Open Helmuth from the project to search its sources")
    client = JiraClient(cloud_id_from_api_base_url(ctx.invocation.api_base_url), user_token)
    try:
        missing = await client.missing_permissions(jira_project_key, [BROWSE_PROJECT])
    except AtlassianTokenRejected as error:
        raise ApiError(403, "forbidden", "Your Jira authorization expired") from error
    except AtlassianError as error:
        raise ApiError(502, "upstream_error", "Jira did not answer the permission check") from error
    if missing:
        raise ApiError(403, "forbidden", "You cannot browse this Jira project")
    try:
        workspace, slug = bitbucket.parse_repository_url(repository_url)
    except bitbucket.InvalidRepositoryUrl as error:
        raise ApiError(
            422,
            "validation_error",
            "The repository URL must look like https://bitbucket.org/<workspace>/<repository>",
        ) from error
    async with connect(ctx.engine) as conn:
        site = await _stored_site(conn, ctx)
    draft = {
        "jira_project_key": jira_project_key,
        "repo_workspace": workspace,
        "repo_slug": slug,
        "repo_token_encrypted": None,
        "is_demo": False,
    }
    return _Target(ctx, draft, site, repo_token=token)


SOURCE_NAMES: dict[str, str] = {
    "confluence_pages": "Confluence",
    "jira_epics": "Jira",
    "jira_components": "Jira",
    "jira_labels": "Jira",
    "repo_paths": "Bitbucket",
    "link": "The source",
}


async def search_sources(
    ctx: RequestContext, kind: SearchKind, q: str, path: str
) -> SourceSearchResponse:
    return await _search(await _load_target(ctx), kind, q, path)


async def search_setup_sources(
    ctx: RequestContext,
    kind: SearchKind,
    q: str,
    path: str,
    jira_project_key: str,
    repository_url: str,
    token: str,
) -> SourceSearchResponse:
    target = await _setup_target(ctx, jira_project_key, repository_url, token)
    return await _search(target, kind, q, path)


async def _search(target: _Target, kind: SearchKind, q: str, path: str) -> SourceSearchResponse:
    text = q.strip() if len(q.strip()) >= MIN_QUERY else ""
    searches: dict[str, Callable[[], Awaitable[list[SourceItem]]]] = {
        "confluence_pages": lambda: _confluence_pages(target, text),
        "jira_epics": lambda: _jira_epics(target, text),
        "jira_components": lambda: _jira_components(target, text),
        "jira_labels": lambda: _jira_labels(target, text),
        "repo_paths": lambda: _repo_paths(target, text, path),
        "link": lambda: _link(target, q),
    }
    try:
        items = await searches[kind]()
    except (
        AtlassianError,
        AtlassianTokenRejected,
        bitbucket.BitbucketUnavailable,
        bitbucket.RepositoryAccessDenied,
    ) as error:
        logger.warning("source search %s failed: %s %s", kind, type(error).__name__, error)
        raise ApiError(
            502, "upstream_error", f"{SOURCE_NAMES[kind]} did not answer the search"
        ) from error
    return SourceSearchResponse(items=items[:MAX_ITEMS])
