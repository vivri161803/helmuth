from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError, ValidationError

from helmuth.db.engine import connect
from helmuth.domain.models import BoardStep, DecisionState
from helmuth.services import drift
from helmuth.services.drift import Correction, PendingTransition
from helmuth.tenancy import Context, find_board

router = APIRouter(prefix="/api/transitions")


class PendingTransitionsResponse(BaseModel):
    items: list[PendingTransition]


class TransitionReviewRequest(BaseModel):
    outcome: Literal["confirmed", "corrected"]
    expected_seq: int = Field(ge=0)
    state: DecisionState | None = None
    statement: str | None = Field(default=None, min_length=1)
    tile_id: UUID | None = None

    @model_validator(mode="after")
    def require_correction_fields(self) -> "TransitionReviewRequest":
        if self.outcome != "corrected":
            return self
        errors: list[InitErrorDetails] = []
        for field_name in ("state", "statement", "tile_id"):
            if field_name not in self.model_fields_set:
                errors.append({"type": "missing", "loc": (field_name,), "input": None})
        if "statement" in self.model_fields_set and self.statement is None:
            errors.append(
                {
                    "type": PydanticCustomError(
                        "value_error", "statement is required when correcting a transition"
                    ),
                    "loc": ("statement",),
                    "input": None,
                }
            )
        if errors:
            raise ValidationError.from_exception_data(self.__class__.__name__, errors)
        return self


class TransitionReviewResponse(BaseModel):
    steps: list[BoardStep]


@router.get("/pending", response_model=PendingTransitionsResponse)
async def pending(ctx: Context) -> PendingTransitionsResponse:
    async with connect(ctx.engine) as conn:
        board = await find_board(conn, ctx.tenant_id)
        if board is None:
            return PendingTransitionsResponse(items=[])
        items = await drift.list_pending_transitions(conn, ctx.tenant_id, board["id"])
    return PendingTransitionsResponse(items=items)


@router.post("/{transition_id}/review", response_model=TransitionReviewResponse)
async def review(
    ctx: Context, transition_id: UUID, body: TransitionReviewRequest
) -> TransitionReviewResponse:
    correction = (
        Correction(state=body.state, statement=body.statement, tile_id=body.tile_id)
        if body.outcome == "corrected" and body.statement is not None
        else None
    )
    steps = await drift.confirm_transition(
        ctx.engine,
        ctx.tenant_id,
        transition_id,
        body.outcome,
        body.expected_seq,
        ctx.invocation.account_id,
        correction,
    )
    return TransitionReviewResponse(steps=steps)
