import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.crypto import encrypt_token
from helmuth.db.engine import connect
from helmuth.db.tables import boards, spec_documents, tenants
from helmuth.domain.models import BoardCreated, Fact, RepositoryRef, Tile, TileCreated, TileSpec
from helmuth.ingest import twg
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
    jira_base_url,
    request_json,
)
from helmuth.ingest.bitbucket import (
    BitbucketUnavailable,
    InvalidRepositoryUrl,
    Repository,
    RepositoryAccessDenied,
    fetch_repository,
)
from helmuth.ingest.confluence import ConfluenceClient, ConfluencePage, get_page
from helmuth.jobs import queue
from helmuth.models import budget
from helmuth.tenancy import RequestContext, find_board

logger = logging.getLogger(__name__)


def _board_exists() -> ApiError:
    return ApiError(409, "board_exists", "This site already has a Helmuth board")


async def verify_repository(repository_url: str, token: str) -> Repository:
    try:
        return await fetch_repository(repository_url, token)
    except InvalidRepositoryUrl as error:
        raise ApiError(
            422,
            "validation_error",
            "The repository URL must look like https://bitbucket.org/<workspace>/<repository>",
            [{"loc": ["body", "repository_url"], "msg": "not a Bitbucket repository URL"}],
        ) from error
    except RepositoryAccessDenied as error:
        raise ApiError(
            400, "invalid_repo_token", "The token cannot read this repository"
        ) from error
    except BitbucketUnavailable as error:
        raise ApiError(502, "upstream_error", "Bitbucket did not answer") from error


async def create_board(
    ctx: RequestContext,
    jira_project_key: str,
    repository_url: str,
    token: str,
    tile_specs: list[TileSpec],
    documents: list[tuple[str, str]],
) -> UUID:
    async with connect(ctx.engine) as conn:
        if await find_board(conn, ctx.tenant_id):
            raise _board_exists()
    repository = await verify_repository(repository_url, token)
    encrypted = encrypt_token(token)
    actor = ctx.invocation.account_id or "system"
    facts: list[Fact] = [
        BoardCreated(
            jira_project_key=jira_project_key,
            repository=RepositoryRef(workspace=repository.workspace, slug=repository.slug),
        )
    ]
    facts.extend(TileCreated(tile=Tile(id=uuid4(), **spec.model_dump())) for spec in tile_specs)
    try:
        async with connect(ctx.engine) as conn:
            board_id: UUID = (
                await conn.execute(
                    boards.insert()
                    .values(
                        tenant_id=ctx.tenant_id,
                        jira_project_key=jira_project_key,
                        status="draft",
                        repo_workspace=repository.workspace,
                        repo_slug=repository.slug,
                        repo_token_encrypted=encrypted,
                    )
                    .returning(boards.c.id)
                )
            ).scalar_one()
            await eventstore.append(conn, ctx.tenant_id, board_id, facts, actor)
            for kind, ref in documents:
                await conn.execute(
                    spec_documents.insert().values(
                        tenant_id=ctx.tenant_id, board_id=board_id, kind=kind, ref=ref
                    )
                )
    except IntegrityError as error:
        async with connect(ctx.engine) as conn:
            if await find_board(conn, ctx.tenant_id):
                raise _board_exists() from error
        raise
    return board_id


def _system_token(ctx: RequestContext) -> str:
    token = ctx.invocation.system_token
    if not token:
        raise ApiError(401, "invalid_fit", "The app system token is missing")
    return token


async def list_confluence_spaces(ctx: RequestContext) -> list[dict[str, str]]:
    client = ConfluenceClient(
        cloud_id_from_api_base_url(ctx.invocation.api_base_url), _system_token(ctx)
    )
    try:
        spaces = await client.spaces()
    except (AtlassianError, AtlassianTokenRejected) as error:
        raise ApiError(502, "upstream_error", "Confluence did not answer") from error
    return [{"key": space["key"], "name": space["name"]} for space in spaces]


async def start_demo(ctx: RequestContext, jira_project_key: str, confluence_space_key: str) -> UUID:
    token = _system_token(ctx)
    today = datetime.now(UTC).date()
    async with connect(ctx.engine) as conn:
        if await find_board(conn, ctx.tenant_id):
            raise _board_exists()
        loaded_on = (
            await conn.execute(
                select(tenants.c.demo_loaded_on)
                .where(tenants.c.id == ctx.tenant_id)
                .with_for_update()
            )
        ).scalar_one()
        if loaded_on == today:
            raise ApiError(
                429, "demo_daily_limit", "The demo project can be loaded once a day per site"
            )
        await budget.check(conn, ctx.tenant_id)
        await conn.execute(
            update(tenants).where(tenants.c.id == ctx.tenant_id).values(demo_loaded_on=today)
        )
    params = {
        "jira_project_key": jira_project_key,
        "confluence_space_key": confluence_space_key,
        "actor": ctx.invocation.account_id or "system",
    }
    return await queue.enqueue(
        ctx.engine, ctx.tenant_id, None, "load_demo", params=params, tokens={"system": token}
    )


SUGGESTED_EPICS = 50
SUGGESTED_PAGES = 20
SUGGESTED_TIMEOUT_SECONDS = 8.0


async def _search_issues(cloud_id: str, token: str, jql: str) -> dict[str, str]:
    body = {"jql": jql, "maxResults": SUGGESTED_EPICS, "fields": ["summary"]}
    result = await request_json(
        "POST", f"{jira_base_url(cloud_id)}/rest/api/3/search/jql", token, body=body
    )
    return {
        str(issue["key"]): str(issue["id"])
        for issue in (result or {}).get("issues") or []
        if issue.get("key") and issue.get("id")
    }


async def _suggestion_issues(cloud_id: str, token: str, jira_project_key: str) -> dict[str, str]:
    escaped = jira_project_key.replace("\\", "\\\\").replace('"', '\\"')
    scope = f'project = "{escaped}"'
    epics = await _search_issues(
        cloud_id, token, f"{scope} AND issuetype = Epic ORDER BY updated DESC"
    )
    return epics or await _search_issues(cloud_id, token, f"{scope} ORDER BY updated DESC")


async def suggested_docs(ctx: RequestContext, jira_project_key: str | None) -> list[dict[str, str]]:
    graph_token = ctx.invocation.user_token or ctx.invocation.system_token
    read_token = ctx.invocation.system_token or ctx.invocation.user_token
    if not graph_token or not read_token or not jira_project_key:
        return []
    cloud_id = cloud_id_from_api_base_url(ctx.invocation.api_base_url)
    site_url = (ctx.invocation.site_url or "").rstrip("/")
    try:
        epics = await _suggestion_issues(cloud_id, read_token, jira_project_key)
        edges = (
            await twg.issue_pages(
                twg.Graph(graph_token, cloud_id, timeout=SUGGESTED_TIMEOUT_SECONDS), epics
            )
            if epics
            else []
        )
    except Exception as error:
        logger.warning("Suggested documents skipped: %s %s", type(error).__name__, str(error)[:300])
        return []
    page_ids = list(
        dict.fromkeys(
            to_ref.rsplit(":", 1)[-1]
            for _, to_ref, relation, _ in edges
            if relation == "issue_page"
        )
    )[:SUGGESTED_PAGES]
    found = await asyncio.gather(
        *(get_page(cloud_id, page_id, read_token) for page_id in page_ids),
        return_exceptions=True,
    )
    pages: list[dict[str, str]] = [
        {
            "id": page.id,
            "title": page.title or page.id,
            "url": f"{site_url}/wiki/pages/viewpage.action?pageId={page.id}",
        }
        for page in found
        if isinstance(page, ConfluencePage)
    ]
    return pages
