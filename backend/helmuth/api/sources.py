from fastapi import APIRouter

from helmuth.services import sources as sources_service
from helmuth.services.sources import SearchKind, SourceSearchResponse
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/sources")


@router.get("/search", response_model=SourceSearchResponse)
async def search(
    ctx: Context, kind: SearchKind, q: str = "", path: str = ""
) -> SourceSearchResponse:
    return await sources_service.search_sources(ctx, kind, q, path)
