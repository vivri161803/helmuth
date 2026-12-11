from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from helmuth.domain.models import BoardStep, DecisionState
from helmuth.services import board_read
from helmuth.services import tiles as tiles_service
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/decisions")


class MoveDecisionRequest(BaseModel):
    tile_id: UUID | None = None


class EvidenceItem(BaseModel):
    source: str
    ref: str
    url: str | None = None
    excerpt: str | None = None
    occurred_at: datetime | None = None


class HistoryFact(BaseModel):
    seq: int
    type: str
    occurred_at: datetime
    actor: str
    summary: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class HistoryDecision(BaseModel):
    id: UUID
    statement: str
    spec_statement: str | None = None
    state: DecisionState
    tile_id: UUID | None = None
    first_contact_at: datetime | None = None
    board_url: str | None = None


class RealignPreviewItem(BaseModel):
    id: UUID
    kind: str
    body: dict[str, Any]
    suggested: bool
    status: str


class FirstContactIssue(BaseModel):
    key: str
    url: str | None = None


class FirstContactDetail(BaseModel):
    date: datetime
    days_after_spec: int | None = None
    born_in_work: bool
    kind: Literal["pull_request", "commit"]
    ref: str
    title: str | None = None
    url: str | None = None
    issue: FirstContactIssue | None = None
    issue_link: Literal["classifier", "attached"] | None = None


class DecisionHistoryResponse(BaseModel):
    decision: HistoryDecision
    facts: list[HistoryFact]
    pending: list[RealignPreviewItem] = Field(default_factory=list)
    first_contact: FirstContactDetail | None = None


@router.post("/{decision_id}/move", response_model=BoardStep)
async def move(ctx: Context, decision_id: UUID, body: MoveDecisionRequest) -> BoardStep:
    return await tiles_service.move_decision(ctx, decision_id, body.tile_id)


@router.get("/{decision_id}/history", response_model=DecisionHistoryResponse)
async def history(ctx: Context, decision_id: UUID) -> DecisionHistoryResponse:
    return DecisionHistoryResponse.model_validate(
        await board_read.read_decision_history(ctx, decision_id)
    )
