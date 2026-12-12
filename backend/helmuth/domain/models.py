from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

GRID_RADIUS = 12


class DecisionState(StrEnum):
    CONFIRMED = "confirmed"
    CHALLENGED = "challenged"
    SUPERSEDED = "superseded"
    ABANDONED = "abandoned"
    NEW = "new"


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


class Decision(BaseModel):
    id: UUID
    statement: str
    spec_statement: str | None = None
    tile_id: UUID | None = None
    slot: int | None = None
    ruin_tile_id: UUID | None = None
    ruin_slot: int | None = None
    state: DecisionState = DecisionState.CONFIRMED
    origin: Literal["baseline", "emerged"] = "baseline"
    quote: str | None = None
    merged_quotes: list[str] = Field(default_factory=list)
    source: dict[str, Any] | None = None
    entities: list[str] = Field(default_factory=list)
    open_transition_id: UUID | None = None
    last_transition_id: UUID | None = None
    pending_state: DecisionState | None = None
    pending_tile_id: UUID | None = None
    needs_reassign: bool = False
    accepted_at: datetime | None = None
    dismissed_at: datetime | None = None
    first_contact_at: datetime | None = None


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


class TileDeleted(BaseModel):
    type: Literal["tile_deleted"] = "tile_deleted"
    tile_id: UUID
    deleted_at: datetime


class TileMove(BaseModel):
    tile_id: UUID
    q: int
    r: int


class TileMoved(BaseModel):
    type: Literal["tile_moved"] = "tile_moved"
    moves: list[TileMove]


class DecisionCreated(BaseModel):
    type: Literal["decision_created"] = "decision_created"
    decision: Decision


class DecisionMoved(BaseModel):
    type: Literal["decision_moved"] = "decision_moved"
    decision_id: UUID
    from_tile: UUID | None = None
    to_tile: UUID | None = None
    manual: bool = False


class BaselineConfirmed(BaseModel):
    type: Literal["baseline_confirmed"] = "baseline_confirmed"
    decision_count: int
    time_zero: datetime


class Evidence(BaseModel):
    source: Literal["jira", "confluence", "bitbucket"]
    ref: str
    url: str | None = None
    excerpt: str = ""
    occurred_at: datetime
    nli: Literal["entail", "contradict", "neutral"]
    adds_detail: bool = False
    proposes_alternative: bool = False
    committed: bool = False
    confidence: float = 0.0
    raw_event_ids: list[UUID] = Field(default_factory=list)


Relation = Literal["confirms", "details", "challenges", "supersedes", "abandons", "unrelated"]


class TransitionProposed(BaseModel):
    type: Literal["transition_proposed"] = "transition_proposed"
    transition_id: UUID
    decision_id: UUID
    from_state: DecisionState | None
    to_state: DecisionState
    relation: Relation
    new_statement: str | None = None
    new_tile_id: UUID | None = None
    evidence: list[Evidence]
    confidence: float = 0.0
    change_id: str = ""
    rationale: str = ""
    reassign: bool = False


class EvidenceAdded(BaseModel):
    type: Literal["evidence_added"] = "evidence_added"
    transition_id: UUID
    decision_id: UUID
    evidence: list[Evidence]
    to_state: DecisionState
    relation: Relation
    new_statement: str | None = None
    new_tile_id: UUID | None = None


class EvidenceAttached(BaseModel):
    type: Literal["evidence_attached"] = "evidence_attached"
    decision_id: UUID
    evidence: list[Evidence]


class TransitionReviewed(BaseModel):
    type: Literal["transition_reviewed"] = "transition_reviewed"
    transition_id: UUID
    decision_id: UUID
    outcome: Literal["confirmed", "corrected"]
    confirmed_state: DecisionState | None = None
    new_statement: str | None = None
    corrected_state: DecisionState | None = None
    corrected_statement: str | None = None
    corrected_tile_id: UUID | None = None
    dismissed_at: datetime | None = None


class FirstContact(BaseModel):
    type: Literal["first_contact"] = "first_contact"
    decision_id: UUID
    date: datetime
    refs: list[str] = Field(default_factory=list)


RealignKind = Literal["update_spec", "open_ticket", "accept"]


class BaselineUpdated(BaseModel):
    type: Literal["baseline_updated"] = "baseline_updated"
    decision_id: UUID
    statement: str
    new_quote: str
    document_ref: str
    version: int


class RealignmentPreviewed(BaseModel):
    type: Literal["realignment_previewed"] = "realignment_previewed"
    preview_id: UUID
    transition_id: UUID
    decision_id: UUID
    kind: RealignKind
    suggested: bool = False
    preview: dict[str, Any] = Field(default_factory=dict)


class RealignmentExecuted(BaseModel):
    type: Literal["realignment_executed"] = "realignment_executed"
    preview_id: UUID
    transition_id: UUID
    decision_id: UUID
    kind: RealignKind
    executed_at: datetime
    reason: str | None = None
    external_ref: str | None = None
    external_url: str | None = None
    external_version: int | None = None


class RealignmentStale(BaseModel):
    type: Literal["realignment_stale"] = "realignment_stale"
    transition_id: UUID
    decision_id: UUID
    preview_id: UUID
    kind: RealignKind
    external_ref: str | None = None
    external_url: str | None = None


Fact = Annotated[
    BoardCreated
    | TileCreated
    | TileDeleted
    | TileMoved
    | DecisionCreated
    | DecisionMoved
    | BaselineConfirmed
    | TransitionProposed
    | EvidenceAdded
    | EvidenceAttached
    | TransitionReviewed
    | FirstContact
    | BaselineUpdated
    | RealignmentPreviewed
    | RealignmentExecuted
    | RealignmentStale,
    Field(discriminator="type"),
]


class StoredEvent(BaseModel):
    seq: int
    occurred_at: datetime
    recorded_at: datetime
    actor: str
    fact: Fact


class BoardState(BaseModel):
    jira_project_key: str | None = None
    status: Literal["draft", "active"] | None = None
    time_zero: datetime | None = None
    tiles: dict[UUID, Tile] = Field(default_factory=dict)
    decisions: dict[UUID, Decision] = Field(default_factory=dict)


class BoardStep(BaseModel):
    seq: int
    type: str
    occurred_at: datetime
    changed_decisions: list[Decision] = Field(default_factory=list)
    changed_tiles: list[Tile] = Field(default_factory=list)


class ReviewAction(BaseModel):
    draft_id: UUID
    action: Literal["accept", "discard", "move"]
    tile_id: UUID | None = None
