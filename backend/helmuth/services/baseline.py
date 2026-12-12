from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import boards, chunks, decisions, draft_decisions, tiles
from helmuth.domain.models import (
    BaselineConfirmed,
    Decision,
    DecisionCreated,
    DecisionState,
    Fact,
    ReviewAction,
)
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


async def _apply_review_actions(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    drafts_by_id: dict[UUID, dict[str, Any]],
    actions: Sequence[ReviewAction],
) -> None:
    if not actions:
        return
    active_tile_ids = {
        row[0]
        for row in (
            await conn.execute(
                select(tiles.c.id).where(
                    tiles.c.board_id == board_id,
                    tiles.c.tenant_id == tenant_id,
                    tiles.c.deleted_at.is_(None),
                )
            )
        ).all()
    }
    for item in actions:
        draft = drafts_by_id.get(item.draft_id)
        if draft is None:
            raise ApiError(404, "not_found", f"Draft decision {item.draft_id} not found")
        if item.action == "move":
            if item.tile_id is not None and item.tile_id not in active_tile_ids:
                raise ApiError(404, "not_found", f"Tile {item.tile_id} not found")
            draft["status"] = "accepted"
            draft["tile_id"] = item.tile_id
            values: dict[str, Any] = {"status": "accepted", "tile_id": item.tile_id}
        else:
            status = "accepted" if item.action == "accept" else "discarded"
            draft["status"] = status
            values = {"status": status}
        await conn.execute(
            update(draft_decisions)
            .where(draft_decisions.c.id == item.draft_id, draft_decisions.c.tenant_id == tenant_id)
            .values(**values)
        )


def _baseline_decision(draft: dict[str, Any]) -> Decision:
    payload = draft["decision"]
    statement = payload["statement"]
    return Decision(
        id=uuid4(),
        statement=statement,
        spec_statement=statement,
        tile_id=draft["tile_id"],
        state=DecisionState.CONFIRMED,
        origin="baseline",
        quote=payload.get("quote"),
        merged_quotes=payload.get("merged_quotes") or [],
        source=payload.get("source"),
        entities=payload.get("entities") or [],
    )


async def review_baseline(
    ctx: RequestContext,
    actions: Sequence[ReviewAction],
    confirm: bool,
) -> UUID | None:
    async with connect(ctx.engine) as conn:
        board_row = (
            (
                await conn.execute(
                    select(boards).where(boards.c.tenant_id == ctx.tenant_id).with_for_update()
                )
            )
            .mappings()
            .first()
        )
        if board_row is None:
            raise _no_board()
        board = dict(board_row)
        if board["status"] != "draft":
            raise ApiError(409, "invalid_state", "The baseline is already confirmed")

        draft_rows = [
            dict(row)
            for row in (
                await conn.execute(
                    select(draft_decisions)
                    .where(
                        draft_decisions.c.board_id == board["id"],
                        draft_decisions.c.tenant_id == ctx.tenant_id,
                    )
                    .order_by(draft_decisions.c.created_at, draft_decisions.c.id)
                )
            ).mappings()
        ]
        drafts_by_id = {row["id"]: row for row in draft_rows}
        await _apply_review_actions(conn, ctx.tenant_id, board["id"], drafts_by_id, actions)

        if not confirm:
            return None

        accepted: list[tuple[Decision, Any]] = []
        pending_ids: list[UUID] = []
        for draft in draft_rows:
            if draft["status"] == "pending":
                draft["status"] = "accepted"
                pending_ids.append(draft["id"])
            if draft["status"] == "accepted":
                accepted.append((_baseline_decision(draft), draft["embedding"]))

        if pending_ids:
            await conn.execute(
                update(draft_decisions)
                .where(
                    draft_decisions.c.id.in_(pending_ids),
                    draft_decisions.c.tenant_id == ctx.tenant_id,
                )
                .values(status="accepted")
            )

        time_zero: datetime = board["time_zero"] or datetime.now(UTC)
        actor = ctx.invocation.account_id or "system"
        facts: list[Fact] = [DecisionCreated(decision=decision) for decision, _ in accepted]
        facts.append(BaselineConfirmed(decision_count=len(accepted), time_zero=time_zero))
        await eventstore.append(
            conn, ctx.tenant_id, board["id"], facts, actor, occurred_at=time_zero
        )
        for decision, embedding in accepted:
            if embedding is not None:
                await conn.execute(
                    update(decisions)
                    .where(
                        decisions.c.id == decision.id,
                        decisions.c.tenant_id == ctx.tenant_id,
                    )
                    .values(embedding=[float(value) for value in embedding])
                )
    return await start_replay(ctx, board["id"])


async def start_replay(ctx: RequestContext, board_id: UUID) -> UUID:
    tokens = {
        name: token
        for name, token in (
            ("system", ctx.invocation.system_token),
            ("user", ctx.invocation.user_token),
        )
        if token
    }
    return await queue.enqueue(ctx.engine, ctx.tenant_id, board_id, "replay", tokens=tokens or None)
