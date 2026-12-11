from uuid import UUID

from sqlalchemy import select

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import boards, decisions, events, labeled_examples, tiles
from helmuth.domain.models import (
    GRID_RADIUS,
    BoardStep,
    DecisionMoved,
    TileMove,
    TileMoved,
    hex_distance_from_center,
)
from helmuth.tenancy import RequestContext


async def move_decision(
    ctx: RequestContext,
    decision_id: UUID,
    tile_id: UUID | None,
) -> BoardStep:
    async with connect(ctx.engine) as conn:
        decision_row = (
            (
                await conn.execute(
                    select(*eventstore.DECISION_COLUMNS).where(
                        decisions.c.id == decision_id,
                        decisions.c.tenant_id == ctx.tenant_id,
                    )
                )
            )
            .mappings()
            .first()
        )
        if decision_row is None:
            raise ApiError(404, "not_found", f"Decision {decision_id} not found")
        board_row = (
            (
                await conn.execute(
                    select(boards)
                    .where(
                        boards.c.id == decision_row["board_id"],
                        boards.c.tenant_id == ctx.tenant_id,
                    )
                    .with_for_update()
                )
            )
            .mappings()
            .first()
        )
        if board_row is None:
            raise ApiError(404, "not_found", "Board not found")
        if board_row["status"] != "active":
            raise ApiError(409, "invalid_state", "The board is not active")
        if tile_id is not None:
            target_tile = (
                await conn.execute(
                    select(tiles.c.id).where(
                        tiles.c.id == tile_id,
                        tiles.c.board_id == board_row["id"],
                        tiles.c.tenant_id == ctx.tenant_id,
                        tiles.c.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if target_tile is None:
                raise ApiError(404, "not_found", f"Tile {tile_id} not found")
        actor = ctx.invocation.account_id or "system"
        fact = DecisionMoved(
            decision_id=decision_id,
            from_tile=decision_row["tile_id"],
            to_tile=tile_id,
            manual=True,
        )
        steps = await eventstore.append(conn, ctx.tenant_id, board_row["id"], [fact], actor)
        step = steps[0]
        event_id = (
            await conn.execute(
                select(events.c.id).where(
                    events.c.tenant_id == ctx.tenant_id,
                    events.c.board_id == board_row["id"],
                    events.c.seq == step.seq,
                )
            )
        ).scalar_one()
        from_tile = decision_row["tile_id"]
        await conn.execute(
            labeled_examples.insert().values(
                tenant_id=ctx.tenant_id,
                board_id=board_row["id"],
                kind="tile",
                input={
                    "decision_id": str(decision_id),
                    "statement": decision_row["statement"],
                    "quote": decision_row["quote"],
                    "from_tile": str(from_tile) if from_tile is not None else None,
                },
                label={"tile_id": str(tile_id) if tile_id is not None else None},
                actor=actor,
                source_event_id=event_id,
            )
        )
        return step


async def move_tile(ctx: RequestContext, tile_id: UUID, q: int, r: int) -> BoardStep:
    if hex_distance_from_center(q, r) > GRID_RADIUS:
        raise ApiError(
            422,
            "validation_error",
            f"The point ({q}, {r}) is outside the board",
            {"q": q, "r": r, "radius": GRID_RADIUS},
        )
    async with connect(ctx.engine) as conn:
        tile_row = (
            (
                await conn.execute(
                    select(tiles.c.id, tiles.c.board_id, tiles.c.q, tiles.c.r).where(
                        tiles.c.id == tile_id,
                        tiles.c.tenant_id == ctx.tenant_id,
                        tiles.c.deleted_at.is_(None),
                    )
                )
            )
            .mappings()
            .first()
        )
        if tile_row is None:
            raise ApiError(404, "not_found", f"Tile {tile_id} not found")
        board_row = (
            (
                await conn.execute(
                    select(boards)
                    .where(
                        boards.c.id == tile_row["board_id"],
                        boards.c.tenant_id == ctx.tenant_id,
                    )
                    .with_for_update()
                )
            )
            .mappings()
            .first()
        )
        if board_row is None:
            raise ApiError(404, "not_found", "Board not found")
        if (tile_row["q"], tile_row["r"]) == (q, r):
            raise ApiError(
                422,
                "validation_error",
                "The tile is already at this point",
                {"q": q, "r": r},
            )
        other_id = (
            await conn.execute(
                select(tiles.c.id).where(
                    tiles.c.board_id == board_row["id"],
                    tiles.c.tenant_id == ctx.tenant_id,
                    tiles.c.deleted_at.is_(None),
                    tiles.c.q == q,
                    tiles.c.r == r,
                )
            )
        ).scalar_one_or_none()
        moves = [TileMove(tile_id=tile_id, q=q, r=r)]
        if other_id is not None:
            moves.append(TileMove(tile_id=other_id, q=tile_row["q"], r=tile_row["r"]))
        actor = ctx.invocation.account_id or "system"
        steps = await eventstore.append(
            conn, ctx.tenant_id, board_row["id"], [TileMoved(moves=moves)], actor
        )
        return steps[0]
