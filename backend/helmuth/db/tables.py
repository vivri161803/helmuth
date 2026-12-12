from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

EMBEDDING_DIMENSIONS = 1536

metadata = MetaData()


def _id() -> Column[object]:
    return Column(
        "id", UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )


def _created_at() -> Column[object]:
    return Column(
        "created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


def _tenant_id() -> Column[object]:
    return Column(
        "tenant_id",
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


def _board_id(nullable: bool = False) -> Column[object]:
    return Column(
        "board_id",
        UUID(as_uuid=True),
        ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=nullable,
    )


tenants = Table(
    "tenants",
    metadata,
    _id(),
    _created_at(),
    Column("installation_id", Text, nullable=False, unique=True),
    Column("site_url", Text),
    Column("api_base_url", Text, nullable=False),
    Column("app_id", Text),
    Column("environment_id", Text),
    Column("last_seen_at", DateTime(timezone=True)),
    Column("personal_data_reported_at", DateTime(timezone=True)),
    Column("demo_loaded_on", Date),
)

boards = Table(
    "boards",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    Column("jira_project_key", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("last_seq", Integer, nullable=False, server_default=text("0")),
    Column("is_demo", Boolean, nullable=False, server_default=text("false")),
    Column("repo_workspace", Text),
    Column("repo_slug", Text),
    Column("repo_token_encrypted", Text),
    Column("confluence_space_key", Text),
    Column("time_zero", DateTime(timezone=True)),
    Column("last_refresh_at", DateTime(timezone=True)),
    Index("uq_boards_tenant", "tenant_id", unique=True),
)

tiles = Table(
    "tiles",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("title", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("biome", Text, nullable=False),
    Column("pawn_set", Text, nullable=False),
    Column("color", Text, nullable=False),
    Column("sources", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("q", Integer, nullable=False),
    Column("r", Integer, nullable=False),
    Column("deleted_at", DateTime(timezone=True)),
    Index(
        "uq_tiles_position",
        "board_id",
        "q",
        "r",
        unique=True,
        postgresql_where=text("deleted_at IS NULL"),
    ),
)

spec_documents = Table(
    "spec_documents",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("kind", Text, nullable=False),
    Column("ref", Text, nullable=False),
    Column("version", Text),
    Column("version_date", DateTime(timezone=True)),
    Column("title", Text),
    Column("fetched_at", DateTime(timezone=True)),
)

chunks = Table(
    "chunks",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    Column(
        "document_id",
        UUID(as_uuid=True),
        ForeignKey("spec_documents.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("section_path", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("version", Text),
)

draft_decisions = Table(
    "draft_decisions",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("chunk_id", UUID(as_uuid=True), ForeignKey("chunks.id", ondelete="CASCADE")),
    Column("decision", JSONB, nullable=False),
    Column("quote_start", Integer),
    Column("quote_end", Integer),
    Column("status", Text, nullable=False, server_default=text("'pending'")),
    Column("tile_id", UUID(as_uuid=True), ForeignKey("tiles.id", ondelete="SET NULL")),
    Column("embedding", Vector(EMBEDDING_DIMENSIONS)),
)

decisions = Table(
    "decisions",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("statement", Text, nullable=False),
    Column("spec_statement", Text),
    Column("tile_id", UUID(as_uuid=True), ForeignKey("tiles.id", ondelete="SET NULL")),
    Column("slot", Integer),
    Column("ruin_tile_id", UUID(as_uuid=True), ForeignKey("tiles.id", ondelete="SET NULL")),
    Column("ruin_slot", Integer),
    Column("state", Text, nullable=False),
    Column("origin", Text, nullable=False),
    Column("quote", Text),
    Column("merged_quotes", JSONB),
    Column("source", JSONB),
    Column("entities", JSONB),
    Column("open_transition_id", UUID(as_uuid=True)),
    Column("last_transition_id", UUID(as_uuid=True)),
    Column("pending_state", Text),
    Column("pending_tile_id", UUID(as_uuid=True), ForeignKey("tiles.id", ondelete="SET NULL")),
    Column("needs_reassign", Boolean, nullable=False, server_default=text("false")),
    Column("accepted_at", DateTime(timezone=True)),
    Column("dismissed_at", DateTime(timezone=True)),
    Column("first_contact_at", DateTime(timezone=True)),
    Column("embedding", Vector(EMBEDDING_DIMENSIONS)),
)

events = Table(
    "events",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("seq", Integer, nullable=False),
    Column("type", Text, nullable=False),
    Column("decision_id", UUID(as_uuid=True)),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("actor", Text, nullable=False),
    Index("uq_events_board_seq", "board_id", "seq", unique=True),
    Index("ix_events_board_occurred", "board_id", "occurred_at"),
)

raw_events = Table(
    "raw_events",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("source", Text, nullable=False),
    Column("external_id", Text, nullable=False),
    Column("version", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("processed_at", DateTime(timezone=True)),
    UniqueConstraint("tenant_id", "source", "kind", "external_id", "version"),
    Index("ix_raw_events_pending", "board_id", "processed_at", "occurred_at"),
)

ingest_cursors = Table(
    "ingest_cursors",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("source", Text, nullable=False),
    Column("last_source_updated_at", DateTime(timezone=True)),
    UniqueConstraint("board_id", "source"),
)

link_map = Table(
    "link_map",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("from_ref", Text, nullable=False),
    Column("to_ref", Text, nullable=False),
    Column("relation", Text, nullable=False),
    Column("source", Text, nullable=False),
    Column("observed_at", DateTime(timezone=True)),
    UniqueConstraint("board_id", "from_ref", "to_ref", "relation"),
)

jobs = Table(
    "jobs",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(nullable=True),
    Column("type", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("phase", Text),
    Column("progress", Integer, nullable=False, server_default=text("0")),
    Column("error", Text),
    Column("result", JSONB),
    Column("started_at", DateTime(timezone=True)),
    Column("heartbeat_at", DateTime(timezone=True)),
    Column("params", JSONB),
    Index(
        "uq_jobs_queued_type",
        "tenant_id",
        "type",
        unique=True,
        postgresql_where=text("status = 'queued'"),
    ),
)

realign_previews = Table(
    "realign_previews",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("decision_id", UUID(as_uuid=True), ForeignKey("decisions.id", ondelete="CASCADE")),
    Column("transition_id", UUID(as_uuid=True)),
    Column("kind", Text, nullable=False),
    Column("body", JSONB, nullable=False),
    Column("suggested", Boolean, nullable=False, server_default=text("false")),
    Column("status", Text, nullable=False, server_default=text("'pending'")),
    Column("external_ref", Text),
    Column("external_url", Text),
    Column("external_version", Integer),
)

mcp_tokens = Table(
    "mcp_tokens",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("label", Text, nullable=False),
    Column("last_used_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
)

labeled_examples = Table(
    "labeled_examples",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("kind", Text, nullable=False),
    Column("input", JSONB, nullable=False),
    Column("label", JSONB, nullable=False),
    Column("actor", Text, nullable=False),
    Column("source_event_id", UUID(as_uuid=True)),
)

issue_checks = Table(
    "issue_checks",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    _board_id(),
    Column("issue_key", Text, nullable=False),
    Column("issue_updated", Text, nullable=False),
    Column("baseline_seq", Integer, nullable=False),
    Column("result", JSONB, nullable=False),
    UniqueConstraint("board_id", "issue_key", "issue_updated", "baseline_seq"),
)

spend = Table(
    "spend",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    Column("day", Date, nullable=False),
    Column("usd", Numeric(12, 6), nullable=False, server_default=text("0")),
    UniqueConstraint("tenant_id", "day"),
)

spend_global = Table(
    "spend_global",
    metadata,
    _id(),
    _created_at(),
    Column("day", Date, nullable=False, unique=True),
    Column("usd", Numeric(12, 6), nullable=False, server_default=text("0")),
)

account_refs = Table(
    "account_refs",
    metadata,
    _id(),
    _created_at(),
    _tenant_id(),
    Column("account_id", Text, nullable=False),
    Column("last_seen_at", DateTime(timezone=True)),
    Column("closed_at", DateTime(timezone=True)),
    UniqueConstraint("tenant_id", "account_id"),
)
