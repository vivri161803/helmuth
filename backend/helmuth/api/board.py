from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from helmuth.domain.models import BoardStep, Decision, Tile
from helmuth.services.board_admin import delete_board
from helmuth.services.board_read import read_board
from helmuth.tenancy import Context

router = APIRouter(prefix="/api")


class JobSummary(BaseModel):
    id: UUID
    type: str
    status: str
    error: str | None


class RepositorySummary(BaseModel):
    workspace: str
    slug: str


class BoardSummary(BaseModel):
    id: UUID
    status: Literal["draft", "active"]
    is_demo: bool
    jira_project_key: str
    repository: RepositorySummary | None
    time_zero: datetime | None
    last_refresh_at: datetime | None
    budget_exceeded: bool = False
    spec_title: str | None = None
    spec_writable: bool = True


class BudgetSummary(BaseModel):
    tenant_limit_usd: float
    global_limit_usd: float
    tenant_spent_usd: float
    exhausted: Literal["tenant", "global"] | None
    resets_at: datetime


class BoardResponse(BaseModel):
    status: Literal["none", "other_project", "draft", "active"]
    board_project_key: str | None
    job: JobSummary | None
    board: BoardSummary | None = None
    tiles: list[Tile] | None = None
    decisions: list[Decision] | None = None
    pending_count: int | None = None
    steps: list[BoardStep] | None = None
    budget: BudgetSummary | None = None


@router.get("/board", response_model=BoardResponse)
async def get_board(
    ctx: Context, project_key: Annotated[str, Query(alias="projectKey", min_length=1)]
) -> BoardResponse:
    return BoardResponse.model_validate(await read_board(ctx, project_key))


@router.delete("/board", status_code=204)
async def remove_board(ctx: Context) -> Response:
    await delete_board(ctx)
    return Response(status_code=204)
