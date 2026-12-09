from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from helmuth.services import baseline as baseline_service
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/baseline")


class ExtractionResponse(BaseModel):
    job_id: UUID


class DraftDecision(BaseModel):
    statement: str
    rationale: str = ""
    alternatives: list[str] = []
    entities: list[str] = []
    quote: str
    merged_quotes: list[str] = []


class DraftItem(BaseModel):
    draft_id: UUID
    decision: DraftDecision
    tile_id: UUID | None
    status: str
    quote: str
    chunk_text: str
    section_path: str
    quote_start: int | None
    quote_end: int | None


class DraftResponse(BaseModel):
    items: list[DraftItem]


@router.post("/extract", response_model=ExtractionResponse)
async def extract(ctx: Context) -> ExtractionResponse:
    return ExtractionResponse(job_id=await baseline_service.start_extraction(ctx))


@router.get("/draft", response_model=DraftResponse)
async def draft(ctx: Context) -> DraftResponse:
    items = await baseline_service.read_draft(ctx)
    return DraftResponse(items=[DraftItem.model_validate(item) for item in items])
