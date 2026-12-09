from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.db.engine import connect
from helmuth.db.tables import jobs, tiles
from helmuth.tenancy import RequestContext, find_board


async def _latest_job(conn: AsyncConnection, ctx: RequestContext) -> dict[str, Any] | None:
    row = (
        (
            await conn.execute(
                select(jobs.c.id, jobs.c.type, jobs.c.status, jobs.c.error)
                .where(jobs.c.tenant_id == ctx.tenant_id)
                .order_by(jobs.c.created_at.desc())
                .limit(1)
            )
        )
        .mappings()
        .first()
    )
    return dict(row) if row else None


async def read_board(ctx: RequestContext, project_key: str) -> dict[str, Any]:
    async with connect(ctx.engine) as conn:
        job = await _latest_job(conn, ctx)
        board = await find_board(conn, ctx.tenant_id)
        if board is None:
            return {"status": "none", "board_project_key": None, "job": job}
        if board["jira_project_key"] != project_key:
            return {
                "status": "other_project",
                "board_project_key": board["jira_project_key"],
                "job": job,
            }
        tile_rows = (
            (
                await conn.execute(
                    select(tiles)
                    .where(tiles.c.tenant_id == ctx.tenant_id, tiles.c.board_id == board["id"])
                    .order_by(tiles.c.created_at, tiles.c.r, tiles.c.q)
                )
            )
            .mappings()
            .all()
        )
    repository = (
        {"workspace": board["repo_workspace"], "slug": board["repo_slug"]}
        if board["repo_workspace"]
        else None
    )
    return {
        "status": board["status"],
        "board_project_key": board["jira_project_key"],
        "job": job,
        "board": {
            "id": board["id"],
            "status": board["status"],
            "is_demo": board["is_demo"],
            "jira_project_key": board["jira_project_key"],
            "repository": repository,
            "time_zero": board["time_zero"],
            "last_refresh_at": board["last_refresh_at"],
        },
        "tiles": [dict(row) for row in tile_rows],
    }
