from typing import Any
from uuid import UUID

from sqlalchemy import select

from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import chunks, draft_decisions
from helmuth.jobs import queue
from helmuth.models import budget
from helmuth.tenancy import RequestContext, find_board


def _no_board() -> ApiError:
    return ApiError(404, "no_board", "This site has no Helmuth board yet")


async def start_extraction(ctx: RequestContext) -> UUID:
    async with connect(ctx.engine) as conn:
        board = await find_board(conn, ctx.tenant_id)
        if board is None:
            raise _no_board()
        if board["status"] != "draft":
            raise ApiError(409, "invalid_state", "The baseline is already confirmed")
        await budget.check(conn, ctx.tenant_id)
    tokens = {"system": ctx.invocation.system_token} if ctx.invocation.system_token else None
    return await queue.enqueue(
        ctx.engine, ctx.tenant_id, board["id"], "build_baseline", tokens=tokens
    )


async def read_draft(ctx: RequestContext) -> list[dict[str, Any]]:
    async with connect(ctx.engine) as conn:
        board = await find_board(conn, ctx.tenant_id)
        if board is None:
            raise _no_board()
        rows = await conn.execute(
            select(
                draft_decisions.c.id,
                draft_decisions.c.decision,
                draft_decisions.c.tile_id,
                draft_decisions.c.status,
                draft_decisions.c.quote_start,
                draft_decisions.c.quote_end,
                chunks.c.text,
                chunks.c.section_path,
            )
            .join(chunks, chunks.c.id == draft_decisions.c.chunk_id)
            .where(
                draft_decisions.c.board_id == board["id"],
                draft_decisions.c.tenant_id == ctx.tenant_id,
            )
            .order_by(draft_decisions.c.created_at, draft_decisions.c.id)
        )
        return [
            {
                "draft_id": row.id,
                "decision": row.decision,
                "tile_id": row.tile_id,
                "status": row.status,
                "quote": row.decision.get("quote", ""),
                "chunk_text": row.text,
                "section_path": row.section_path,
                "quote_start": row.quote_start,
                "quote_end": row.quote_end,
            }
            for row in rows
        ]
