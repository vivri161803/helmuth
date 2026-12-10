from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.services import drift
from helmuth.tenancy import Context, find_board

router = APIRouter(prefix="/rovo")


class RovoRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    context: dict[str, Any] | None = None


class DriftSummaryRequest(RovoRequest):
    since: datetime | date | None = None


class DecisionHistoryRequest(RovoRequest):
    decision_id: UUID


class CheckAgainstSpecRequest(RovoRequest):
    text: str = Field(min_length=1)


class RovoResponse(BaseModel):
    summary: str
    items: Any


class RovoDecisionHistoryResponse(RovoResponse):
    decision: dict[str, Any]


async def _active_board_id(conn: AsyncConnection, ctx: Context) -> tuple[UUID, datetime | None]:
    board = await find_board(conn, ctx.tenant_id)
    if board is None:
        raise ApiError(404, "no_board", "Helmuth has no board on this site yet")
    if board["status"] != "active":
        raise ApiError(409, "invalid_state", "The baseline of the board is not confirmed yet")
    return board["id"], board["time_zero"]


def _as_moment(value: datetime | date | None, fallback: datetime | None) -> datetime:
    if value is None:
        return fallback or datetime.min.replace(tzinfo=UTC)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime(value.year, value.month, value.day, tzinfo=UTC)


def _drift_text(
    tiles: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    since: datetime,
    board_url: str | None,
) -> str:
    drifting = [tile for tile in tiles if tile["drift_count"]]
    lines = [
        f"{sum(tile['drift_count'] for tile in drifting)} decisions in drift; "
        f"{len(changes)} changes since {since.date().isoformat()}."
    ]
    lines.extend(f"- {tile['title']}: {tile['drift_count']} in drift" for tile in drifting)
    lines.extend(
        f"- {change['statement']} is now {change['state']} ({change['relation']}), "
        f"{change['occurred_at'].date().isoformat()}: {change['board_url']}"
        for change in changes
    )
    if board_url:
        lines.append(f"Helmuth board: {board_url}")
    return "\n".join(lines)


@router.post("/get_drift_summary", response_model=RovoResponse)
async def get_drift_summary(ctx: Context, body: DriftSummaryRequest) -> RovoResponse:
    async with connect(ctx.engine) as conn:
        board_id, time_zero = await _active_board_id(conn, ctx)
        since = _as_moment(body.since, time_zero)
        result = await drift.get_drift_summary(conn, ctx.tenant_id, board_id, since)
    text = _drift_text(result["tiles"], result["changes"], since, result["board_url"])
    return RovoResponse(summary=text, items=result)


@router.post("/get_decision_history", response_model=RovoDecisionHistoryResponse)
async def get_decision_history(
    ctx: Context, body: DecisionHistoryRequest
) -> RovoDecisionHistoryResponse:
    async with connect(ctx.engine) as conn:
        await _active_board_id(conn, ctx)
        history = await drift.get_decision_history(conn, ctx.tenant_id, body.decision_id)
    decision = history["decision"]
    lines = [f"{decision['statement']} is {decision['state']}: {decision['board_url']}"]
    lines.extend(
        f"- {fact['occurred_at'].date().isoformat()}: {fact['summary']}"
        for fact in history["facts"]
    )
    return RovoDecisionHistoryResponse(
        summary="\n".join(lines), items=history["facts"], decision=history["decision"]
    )


@router.post("/check_against_spec", response_model=RovoResponse)
async def check_against_spec(ctx: Context, body: CheckAgainstSpecRequest) -> RovoResponse:
    async with connect(ctx.engine) as conn:
        board_id, _ = await _active_board_id(conn, ctx)
    result = await drift.check_against_spec(ctx.engine, ctx.tenant_id, board_id, body.text)
    contradictions = [m for m in result["matches"] if m["relation"] == "challenges"]
    if contradictions:
        lines = [
            f"Contradicts: {m['statement']} (section {m['section'] or 'unknown'}), "
            f'quote: "{m["quote"] or ""}". Decision on the board: {m["board_url"]}'
            for m in contradictions
        ]
    else:
        lines = ["Consistent with the specification: no decision is contradicted."]
    return RovoResponse(summary="\n".join(lines), items=result["matches"])


@router.post("/list_pending_transitions", response_model=RovoResponse)
async def list_pending_transitions(ctx: Context, body: RovoRequest) -> RovoResponse:
    async with connect(ctx.engine) as conn:
        board_id, _ = await _active_board_id(conn, ctx)
        items = await drift.list_pending_transitions(conn, ctx.tenant_id, board_id)
    lines = [f"{len(items)} transitions are waiting for review on the board."]
    lines.extend(
        f"- {item.statement}: {item.from_state} -> {item.to_state} "
        f"(confidence {item.confidence:.2f}): {item.board_url}"
        for item in items
    )
    return RovoResponse(summary="\n".join(lines), items=[item.model_dump() for item in items])
