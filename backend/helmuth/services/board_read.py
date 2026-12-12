from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.config import get_settings
from helmuth.db.engine import connect
from helmuth.db.tables import decisions, jobs, realign_previews, spec_documents, tiles
from helmuth.domain import projection
from helmuth.models import budget
from helmuth.services import drift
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


async def _budget_exceeded(conn: AsyncConnection, tenant_id: UUID) -> bool:
    try:
        await budget.check(conn, tenant_id)
    except budget.BudgetExceeded:
        return True
    return False


async def read_board(ctx: RequestContext, project_key: str) -> dict[str, Any]:
    response = await _read_board(ctx, project_key)
    async with connect(ctx.engine) as conn:
        spending = await budget.status(conn, ctx.tenant_id)
    response["budget"] = {
        "tenant_limit_usd": spending.tenant_limit_usd,
        "global_limit_usd": spending.global_limit_usd,
        "tenant_spent_usd": spending.tenant_spent_usd,
        "exhausted": spending.exhausted,
        "resets_at": spending.resets_at,
    }
    return response


async def _read_board(ctx: RequestContext, project_key: str) -> dict[str, Any]:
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
                    .where(
                        tiles.c.tenant_id == ctx.tenant_id,
                        tiles.c.board_id == board["id"],
                        tiles.c.deleted_at.is_(None),
                    )
                    .order_by(tiles.c.created_at, tiles.c.r, tiles.c.q)
                )
            )
            .mappings()
            .all()
        )
        budget_exceeded = await _budget_exceeded(conn, ctx.tenant_id)
        spec_title = (
            await conn.execute(
                select(spec_documents.c.title)
                .where(
                    spec_documents.c.tenant_id == ctx.tenant_id,
                    spec_documents.c.board_id == board["id"],
                    spec_documents.c.kind == "confluence",
                )
                .order_by(spec_documents.c.created_at, spec_documents.c.id)
                .limit(1)
            )
        ).scalar_one_or_none()
        loaded_decisions = None
        pending_count = None
        board_steps = None
        if board["status"] == "active":
            decision_rows = (
                (
                    await conn.execute(
                        select(*eventstore.DECISION_COLUMNS)
                        .where(
                            decisions.c.tenant_id == ctx.tenant_id,
                            decisions.c.board_id == board["id"],
                            decisions.c.dismissed_at.is_(None),
                        )
                        .order_by(decisions.c.created_at, decisions.c.id)
                    )
                )
                .mappings()
                .all()
            )
            loaded_decisions = [eventstore.decision_from_row(row) for row in decision_rows]
            pending_count = sum(
                1 for decision in loaded_decisions if decision.open_transition_id is not None
            )
            stored_events = await eventstore.load(conn, ctx.tenant_id, board["id"])
            board_steps = projection.steps(stored_events)
    repository = (
        {"workspace": board["repo_workspace"], "slug": board["repo_slug"]}
        if board["repo_workspace"]
        else None
    )
    response: dict[str, Any] = {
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
            "budget_exceeded": budget_exceeded,
            "spec_title": spec_title,
            "spec_writable": get_settings().confluence_write_enabled,
        },
        "tiles": [dict(row) for row in tile_rows],
    }
    if board["status"] == "active":
        response["decisions"] = loaded_decisions
        response["pending_count"] = pending_count
        response["steps"] = board_steps
    return response


async def read_decision_history(ctx: RequestContext, decision_id: UUID) -> dict[str, Any]:
    async with connect(ctx.engine) as conn:
        history = await drift.get_decision_history(conn, ctx.tenant_id, decision_id)
        previews = (
            await conn.execute(
                select(
                    realign_previews.c.id,
                    realign_previews.c.kind,
                    realign_previews.c.body,
                    realign_previews.c.suggested,
                    realign_previews.c.status,
                )
                .where(
                    realign_previews.c.tenant_id == ctx.tenant_id,
                    realign_previews.c.decision_id == decision_id,
                    realign_previews.c.status == "pending",
                )
                .order_by(realign_previews.c.created_at)
            )
        ).mappings()
        pending = [dict(row) for row in previews]
    return {**history, "pending": pending}
