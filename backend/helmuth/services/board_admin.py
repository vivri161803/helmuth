from uuid import UUID

from sqlalchemy import delete, exists
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import boards, jobs
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.ingest.jira import JiraClient
from helmuth.services.baseline import start_replay
from helmuth.tenancy import RequestContext, find_board

PROJECT_ADMIN = "ADMINISTER_PROJECTS"
JIRA_ADMIN = "ADMINISTER"
ACTIVE_JOB_STATUSES = ("queued", "running")


async def refresh(ctx: RequestContext) -> UUID:
    async with connect(ctx.engine) as conn:
        board = await find_board(conn, ctx.tenant_id)
    if board is None:
        raise ApiError(404, "no_board", "This site has no Helmuth board yet")
    if board["status"] != "active":
        raise ApiError(409, "invalid_state", "Confirm the baseline before refreshing the board")
    return await start_replay(ctx, board["id"])


async def _require_project_admin(ctx: RequestContext, project_key: str) -> None:
    token = ctx.invocation.user_token
    if not token:
        raise ApiError(403, "forbidden", "Only a project administrator can delete the board")
    client = JiraClient(cloud_id_from_api_base_url(ctx.invocation.api_base_url), token)
    try:
        missing = await client.missing_permissions(project_key, [PROJECT_ADMIN])
        if missing:
            missing = await client.missing_permissions(project_key, [JIRA_ADMIN])
    except AtlassianTokenRejected as error:
        raise ApiError(403, "forbidden", "Your Jira authorization expired") from error
    except AtlassianError as error:
        raise ApiError(502, "upstream_error", "Jira did not answer the permission check") from error
    if missing:
        raise ApiError(403, "forbidden", "Only a project administrator can delete the board")


async def _delete_when_idle(conn: AsyncConnection, ctx: RequestContext, board_id: UUID) -> bool:
    busy = exists().where(jobs.c.tenant_id == ctx.tenant_id, jobs.c.status.in_(ACTIVE_JOB_STATUSES))
    deleted = (
        await conn.execute(
            delete(boards)
            .where(boards.c.id == board_id, boards.c.tenant_id == ctx.tenant_id, ~busy)
            .returning(boards.c.id)
        )
    ).scalar_one_or_none()
    return deleted is not None


async def delete_board(ctx: RequestContext) -> None:
    async with connect(ctx.engine) as conn:
        board = await find_board(conn, ctx.tenant_id)
    if board is None:
        raise ApiError(404, "no_board", "This site has no Helmuth board yet")
    await _require_project_admin(ctx, board["jira_project_key"])
    async with connect(ctx.engine) as conn:
        deleted = await _delete_when_idle(conn, ctx, board["id"])
    if not deleted:
        raise ApiError(409, "invalid_state", "Wait for the running job to finish before deleting")
