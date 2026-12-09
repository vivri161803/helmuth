from typing import Any
from uuid import UUID

from sqlalchemy import select

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import boards, decisions, events, labeled_examples, realign_previews, tiles
from helmuth.domain.models import BoardStep, DecisionMoved
from helmuth.tenancy import RequestContext


def _summarize_fact(event_type: str, payload: dict[str, Any], tile_titles: dict[str, str]) -> str:
    if event_type == "decision_created":
        decision_data = payload.get("decision")
        if isinstance(decision_data, dict) and decision_data.get("origin") == "emerged":
            return "New decision emerged from project activity."
        return "Decision created from the specification."
    if event_type == "decision_moved":
        to_tile = payload.get("to_tile")
        target = tile_titles.get(str(to_tile), "another tile") if to_tile else "Other"
        if payload.get("manual"):
            return f"Moved to {target} by a person."
        return f"Moved to {target}."
    return f"{event_type.replace('_', ' ').capitalize()}."


def _extract_evidence(event_type: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    if event_type == "decision_created":
        decision_data = payload.get("decision")
        if isinstance(decision_data, dict):
            source = decision_data.get("source")
            if isinstance(source, dict) and source.get("ref"):
                return [
                    {
                        "kind": str(source.get("kind") or "spec"),
                        "ref": str(source["ref"]),
                        "title": source.get("title"),
                        "url": source.get("url"),
                        "section": source.get("section"),
                        "quote": decision_data.get("quote"),
                    }
                ]
    return []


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


async def get_decision_history(ctx: RequestContext, decision_id: UUID) -> dict[str, Any]:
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
        board_id = decision_row["board_id"]
        tile_rows = (
            await conn.execute(
                select(tiles.c.id, tiles.c.title).where(
                    tiles.c.tenant_id == ctx.tenant_id,
                    tiles.c.board_id == board_id,
                )
            )
        ).all()
        tile_titles = {str(row.id): row.title for row in tile_rows}
        event_rows = (
            (
                await conn.execute(
                    select(
                        events.c.seq,
                        events.c.type,
                        events.c.occurred_at,
                        events.c.actor,
                        events.c.payload,
                    )
                    .where(
                        events.c.tenant_id == ctx.tenant_id,
                        events.c.board_id == board_id,
                        events.c.decision_id == decision_id,
                    )
                    .order_by(events.c.seq)
                )
            )
            .mappings()
            .all()
        )
        pending_rows = (
            (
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
            )
            .mappings()
            .all()
        )
    facts = [
        {
            "seq": row["seq"],
            "type": row["type"],
            "occurred_at": row["occurred_at"],
            "actor": row["actor"],
            "summary": _summarize_fact(row["type"], row["payload"], tile_titles),
            "evidence": _extract_evidence(row["type"], row["payload"]),
        }
        for row in event_rows
    ]
    return {
        "decision": eventstore.decision_from_row(decision_row),
        "facts": facts,
        "pending": [dict(row) for row in pending_rows],
    }
