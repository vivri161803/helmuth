from uuid import UUID

from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.services.baseline import start_replay
from helmuth.tenancy import RequestContext, find_board


async def refresh(ctx: RequestContext) -> UUID:
    async with connect(ctx.engine) as conn:
        board = await find_board(conn, ctx.tenant_id)
    if board is None:
        raise ApiError(404, "no_board", "This site has no Helmuth board yet")
    if board["status"] != "active":
        raise ApiError(409, "invalid_state", "Confirm the baseline before refreshing the board")
    return await start_replay(ctx, board["id"])
