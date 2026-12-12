from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from helmuth.domain.models import BoardStep, RealignKind
from helmuth.services import realign
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/realign")


class RealignPreviewRequest(BaseModel):
    kind: RealignKind
    decision_id: UUID
    transition_id: UUID
    reason: str | None = None

    @model_validator(mode="after")
    def require_reason_for_accept(self) -> "RealignPreviewRequest":
        if self.kind == "accept" and not (self.reason or "").strip():
            raise ValueError("A reason is required to accept the current version")
        return self


class RealignPreviewResponse(BaseModel):
    preview_id: UUID
    kind: RealignKind
    suggested: bool
    body: dict[str, Any]


class RealignPreviewState(RealignPreviewResponse):
    status: str
    external_ref: str | None = None
    external_url: str | None = None
    external_version: int | None = None


class RealignExecuteResponse(BaseModel):
    status: str
    external_ref: str | None = None
    external_url: str | None = None
    external_version: int | None = None
    steps: list[BoardStep] = Field(default_factory=list)


@router.post("/preview", response_model=RealignPreviewResponse)
async def preview(ctx: Context, body: RealignPreviewRequest) -> RealignPreviewResponse:
    result = await realign.preview(
        ctx, body.kind, body.decision_id, body.transition_id, body.reason
    )
    return RealignPreviewResponse.model_validate(result)


@router.get("/{preview_id}", response_model=RealignPreviewState)
async def read(ctx: Context, preview_id: UUID) -> RealignPreviewState:
    return RealignPreviewState.model_validate(await realign.read(ctx, preview_id))


@router.post("/{preview_id}/execute", response_model=RealignExecuteResponse)
async def execute(ctx: Context, preview_id: UUID) -> RealignExecuteResponse:
    return RealignExecuteResponse.model_validate(await realign.execute(ctx, preview_id))
