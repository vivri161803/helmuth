from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from helmuth.domain.models import BoardStep, Tile, TileSpec
from helmuth.services import tiles as tiles_service
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/tiles")


class MoveTileRequest(BaseModel):
    q: int
    r: int


@router.post("/{tile_id}/move", response_model=BoardStep)
async def move(ctx: Context, tile_id: UUID, body: MoveTileRequest) -> BoardStep:
    return await tiles_service.move_tile(ctx, tile_id, body.q, body.r)


class DeleteTileResponse(BaseModel):
    job_id: UUID | None


@router.post("", response_model=Tile)
async def create(ctx: Context, body: TileSpec) -> Tile:
    return await tiles_service.create_tile(ctx, body)


@router.delete("/{tile_id}", response_model=DeleteTileResponse)
async def delete(ctx: Context, tile_id: UUID) -> DeleteTileResponse:
    return DeleteTileResponse(job_id=await tiles_service.delete_tile(ctx, tile_id))
