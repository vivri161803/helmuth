from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

GRID_RADIUS = 2


def hex_distance_from_center(q: int, r: int) -> int:
    return max(abs(q), abs(r), abs(q + r))


class TileSources(BaseModel):
    confluence_pages: list[str] = Field(default_factory=list)
    jira_epics: list[str] = Field(default_factory=list)
    jira_components: list[str] = Field(default_factory=list)
    jira_labels: list[str] = Field(default_factory=list)
    repo_paths: list[str] = Field(default_factory=list)


class TileSpec(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=500)
    biome: str = Field(min_length=1)
    pawn_set: str = Field(min_length=1)
    color: str = Field(min_length=1)
    q: int = Field(ge=-GRID_RADIUS, le=GRID_RADIUS)
    r: int = Field(ge=-GRID_RADIUS, le=GRID_RADIUS)
    sources: TileSources = Field(default_factory=TileSources)


class Tile(TileSpec):
    id: UUID
    deleted_at: datetime | None = None


class RepositoryRef(BaseModel):
    workspace: str
    slug: str


class BoardCreated(BaseModel):
    type: Literal["board_created"] = "board_created"
    jira_project_key: str
    repository: RepositoryRef | None = None
    demo: bool = False


class TileCreated(BaseModel):
    type: Literal["tile_created"] = "tile_created"
    tile: Tile


Fact = Annotated[BoardCreated | TileCreated, Field(discriminator="type")]


class BoardState(BaseModel):
    jira_project_key: str | None = None
    status: Literal["draft", "active"] | None = None
    tiles: dict[UUID, Tile] = Field(default_factory=dict)


class BoardStep(BaseModel):
    seq: int
    type: str
    occurred_at: datetime
    changed_tiles: list[Tile] = Field(default_factory=list)
