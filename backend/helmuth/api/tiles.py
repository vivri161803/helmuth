from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from helmuth.domain.models import BoardStep
from helmuth.services import tiles as tiles_service
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/tiles")


class MoveTileRequest(BaseModel):
    q: int
    r: int


@router.post("/{tile_id}/move", response_model=BoardStep)
async def move(ctx: Context, tile_id: UUID, body: MoveTileRequest) -> BoardStep:
    return await tiles_service.move_tile(ctx, tile_id, body.q, body.r)
