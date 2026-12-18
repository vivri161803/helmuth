from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from helmuth.domain.models import GRID_RADIUS, TileSpec, hex_distance_from_center
from helmuth.services import setup as setup_service
from helmuth.services import sources as sources_service
from helmuth.services.sources import SearchKind, SourceSearchResponse
from helmuth.tenancy import Context

router = APIRouter(prefix="/api/setup")


class RepositoryVerifyRequest(BaseModel):
    repository_url: str = Field(min_length=1, max_length=500)
    token: str = Field(min_length=1, max_length=1000)


class RepositoryVerifyResponse(BaseModel):
    workspace: str
    slug: str
    name: str


class SpecDocumentRef(BaseModel):
    kind: Literal["confluence", "repo_file"]
    ref: str = Field(min_length=1, max_length=500)


class BoardSetupRequest(BaseModel):
    jira_project_key: str = Field(min_length=1, max_length=50)
    repository_url: str = Field(min_length=1, max_length=500)
    token: str = Field(min_length=1, max_length=1000)
    tiles: list[TileSpec] = Field(min_length=1, max_length=19)
    spec_documents: list[SpecDocumentRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def tiles_fit_the_grid(self) -> "BoardSetupRequest":
        positions = [(tile.q, tile.r) for tile in self.tiles]
        if any(hex_distance_from_center(q, r) > GRID_RADIUS for q, r in positions):
            raise ValueError("tile outside the board")
        if len(set(positions)) != len(positions):
            raise ValueError("two tiles share a position")
        return self


class BoardSetupResponse(BaseModel):
    board_id: UUID


@router.post("/repository/verify", response_model=RepositoryVerifyResponse)
async def verify_repository(
    body: RepositoryVerifyRequest, ctx: Context
) -> RepositoryVerifyResponse:
    repository = await setup_service.verify_repository(body.repository_url, body.token)
    return RepositoryVerifyResponse(
        workspace=repository.workspace, slug=repository.slug, name=repository.name
    )


@router.post("/board", response_model=BoardSetupResponse, status_code=201)
async def create_board(body: BoardSetupRequest, ctx: Context) -> BoardSetupResponse:
    board_id = await setup_service.create_board(
        ctx,
        jira_project_key=body.jira_project_key,
        repository_url=body.repository_url,
        token=body.token,
        tile_specs=body.tiles,
        documents=[(document.kind, document.ref) for document in body.spec_documents],
    )
    return BoardSetupResponse(board_id=board_id)


class DemoRequest(BaseModel):
    jira_project_key: str = Field(min_length=1, max_length=50)
    confluence_space_key: str = Field(min_length=1, max_length=255)


class DemoResponse(BaseModel):
    job_id: UUID


class ConfluenceSpace(BaseModel):
    key: str
    name: str


class ConfluenceSpacesResponse(BaseModel):
    spaces: list[ConfluenceSpace]


@router.get("/confluence-spaces", response_model=ConfluenceSpacesResponse)
async def confluence_spaces(ctx: Context) -> ConfluenceSpacesResponse:
    spaces = await setup_service.list_confluence_spaces(ctx)
    return ConfluenceSpacesResponse(spaces=[ConfluenceSpace(**space) for space in spaces])


@router.post("/demo", response_model=DemoResponse)
async def load_demo(body: DemoRequest, ctx: Context) -> DemoResponse:
    job_id = await setup_service.start_demo(ctx, body.jira_project_key, body.confluence_space_key)
    return DemoResponse(job_id=job_id)


class SuggestedPage(BaseModel):
    id: str
    title: str
    url: str


class SuggestedDocsResponse(BaseModel):
    pages: list[SuggestedPage]


@router.get("/suggested-docs", response_model=SuggestedDocsResponse)
async def suggested_docs(
    ctx: Context, jira_project_key: str | None = None
) -> SuggestedDocsResponse:
    pages = await setup_service.suggested_docs(ctx, jira_project_key)
    return SuggestedDocsResponse(pages=[SuggestedPage(**page) for page in pages])


class SetupSourceSearchRequest(BaseModel):
    kind: SearchKind
    q: str = Field(default="", max_length=500)
    path: str = Field(default="", max_length=500)
    jira_project_key: str = Field(min_length=1, max_length=50)
    repository_url: str = Field(min_length=1, max_length=500)
    token: str = Field(min_length=1, max_length=1000)


@router.post("/sources/search", response_model=SourceSearchResponse)
async def search_setup_sources(
    body: SetupSourceSearchRequest, ctx: Context
) -> SourceSearchResponse:
    return await sources_service.search_setup_sources(
        ctx,
        body.kind,
        body.q,
        body.path,
        body.jira_project_key,
        body.repository_url,
        body.token,
    )
