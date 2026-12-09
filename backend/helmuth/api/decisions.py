from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from helmuth.domain.models import BoardStep, Decision
from helmuth.services import decisions as decisions_service
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/decisions")


class MoveDecisionRequest(BaseModel):
    tile_id: UUID | None = None


class EvidenceItem(BaseModel):
    kind: str
    ref: str
    title: str | None = None
    url: str | None = None
    section: str | None = None
    quote: str | None = None


class HistoryFact(BaseModel):
    seq: int
    type: str
    occurred_at: datetime
    actor: str
    summary: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class RealignPreviewItem(BaseModel):
    id: UUID
    kind: str
    body: dict[str, Any]
    suggested: bool
    status: str


class DecisionHistoryResponse(BaseModel):
    decision: Decision
    facts: list[HistoryFact]
    pending: list[RealignPreviewItem] = Field(default_factory=list)


@router.post("/{decision_id}/move", response_model=BoardStep)
async def move(ctx: Context, decision_id: UUID, body: MoveDecisionRequest) -> BoardStep:
    return await decisions_service.move_decision(ctx, decision_id, body.tile_id)


@router.get("/{decision_id}/history", response_model=DecisionHistoryResponse)
async def history(ctx: Context, decision_id: UUID) -> DecisionHistoryResponse:
    return DecisionHistoryResponse.model_validate(
        await decisions_service.get_decision_history(ctx, decision_id)
    )
