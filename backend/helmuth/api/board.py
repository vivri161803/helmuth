from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from helmuth.domain.models import Tile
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


class BoardResponse(BaseModel):
    status: Literal["none", "other_project", "draft", "active"]
    board_project_key: str | None
    job: JobSummary | None
    board: BoardSummary | None = None
    tiles: list[Tile] | None = None


@router.get("/board", response_model=BoardResponse)
async def get_board(
    ctx: Context, project_key: Annotated[str, Query(alias="projectKey", min_length=1)]
) -> BoardResponse:
    return BoardResponse.model_validate(await read_board(ctx, project_key))
