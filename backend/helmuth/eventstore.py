from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.db.tables import boards, decisions, events, tiles
from helmuth.domain import projection
from helmuth.domain.models import (
    BaselineConfirmed,
    BaselineUpdated,
    BoardState,
    BoardStep,
    Decision,
    DecisionCreated,
    DecisionMoved,
    EvidenceAdded,
    EvidenceAttached,
    Fact,
    FirstContact,
    RealignmentExecuted,
    RealignmentPreviewed,
    RealignmentStale,
    StoredEvent,
    Tile,
    TransitionProposed,
    TransitionReviewed,
)

DECISION_COLUMNS = [column for column in decisions.c if column.name != "embedding"]
_FACT_ADAPTER: TypeAdapter[Fact] = TypeAdapter(Fact)


def decision_from_row(row: Mapping[Any, Any]) -> Decision:
    data = dict(row)
    if data.get("merged_quotes") is None:
        data["merged_quotes"] = []
    if data.get("entities") is None:
        data["entities"] = []
    return Decision.model_validate(data)


async def _load_state(conn: AsyncConnection, tenant_id: UUID, board_id: UUID) -> BoardState:
    board = (
        await conn.execute(
            select(boards.c.jira_project_key, boards.c.status, boards.c.time_zero).where(
                boards.c.id == board_id, boards.c.tenant_id == tenant_id
            )
        )
    ).one()
    tile_rows = (
        await conn.execute(
            select(tiles).where(tiles.c.board_id == board_id, tiles.c.tenant_id == tenant_id)
        )
    ).mappings()
    loaded_tiles = {row["id"]: Tile.model_validate(dict(row)) for row in tile_rows}
    decision_rows = (
        await conn.execute(
            select(*DECISION_COLUMNS).where(
                decisions.c.board_id == board_id, decisions.c.tenant_id == tenant_id
            )
        )
    ).mappings()
    loaded_decisions = {row["id"]: decision_from_row(row) for row in decision_rows}
    return BoardState(
        jira_project_key=board.jira_project_key,
        status=board.status,
        time_zero=board.time_zero,
        tiles=loaded_tiles,
        decisions=loaded_decisions,
    )


PARKING_Q = -1_000_000


async def _park_tiles(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, changed: Sequence[Tile]
) -> None:
    for index, tile in enumerate(changed):
        await conn.execute(
            update(tiles)
            .where(
                tiles.c.id == tile.id,
                tiles.c.tenant_id == tenant_id,
                tiles.c.board_id == board_id,
            )
            .values(q=PARKING_Q - index, r=0)
        )


async def _save_tiles(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, changed: Sequence[Tile]
) -> None:
    if len(changed) > 1:
        await _park_tiles(conn, tenant_id, board_id, changed)
    for tile in changed:
        values: dict[str, Any] = {
            **tile.model_dump(mode="json", exclude={"id"}),
            "id": tile.id,
            "deleted_at": tile.deleted_at,
            "tenant_id": tenant_id,
            "board_id": board_id,
        }
        statement = insert(tiles).values(**values)
        statement = statement.on_conflict_do_update(
            index_elements=[tiles.c.id],
            set_={key: statement.excluded[key] for key in values if key != "id"},
        )
        await conn.execute(statement)


async def _save_decisions(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    before: BoardState,
    changed: Sequence[Decision],
) -> None:
    for decision in changed:
        values: dict[str, Any] = {
            "id": decision.id,
            "tenant_id": tenant_id,
            "board_id": board_id,
            "statement": decision.statement,
            "spec_statement": decision.spec_statement,
            "tile_id": decision.tile_id,
            "slot": decision.slot,
            "ruin_tile_id": decision.ruin_tile_id,
            "ruin_slot": decision.ruin_slot,
            "state": str(decision.state),
            "origin": decision.origin,
            "quote": decision.quote,
            "merged_quotes": decision.merged_quotes,
            "source": decision.source,
            "entities": decision.entities,
            "open_transition_id": decision.open_transition_id,
            "last_transition_id": decision.last_transition_id,
            "pending_state": (
                str(decision.pending_state) if decision.pending_state is not None else None
            ),
            "pending_tile_id": decision.pending_tile_id,
            "needs_reassign": decision.needs_reassign,
            "accepted_at": decision.accepted_at,
            "dismissed_at": decision.dismissed_at,
            "first_contact_at": decision.first_contact_at,
        }
        statement = insert(decisions).values(**values)
        update_values: dict[str, Any] = {
            key: statement.excluded[key] for key in values if key != "id"
        }
        previous = before.decisions.get(decision.id)
        if previous is not None and previous.statement != decision.statement:
            update_values["embedding"] = None
        statement = statement.on_conflict_do_update(
            index_elements=[decisions.c.id],
            set_=update_values,
        )
        await conn.execute(statement)


def _event_decision_id(fact: Fact) -> UUID | None:
    if isinstance(fact, DecisionCreated):
        return fact.decision.id
    if isinstance(
        fact,
        DecisionMoved
        | TransitionProposed
        | EvidenceAdded
        | EvidenceAttached
        | TransitionReviewed
        | FirstContact
        | BaselineUpdated
        | RealignmentPreviewed
        | RealignmentExecuted
        | RealignmentStale,
    ):
        return fact.decision_id
    return None


def _event_occurred_at(fact: Fact, occurred_at: datetime | None, recorded_at: datetime) -> datetime:
    if occurred_at is not None:
        return occurred_at
    if isinstance(fact, BaselineConfirmed):
        return fact.time_zero
    if isinstance(fact, FirstContact):
        return fact.date
    return recorded_at


async def append(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    facts: Sequence[Fact],
    actor: str,
    occurred_at: datetime | None = None,
) -> list[BoardStep]:
    if not facts:
        return []
    last_seq = (
        await conn.execute(
            update(boards)
            .where(boards.c.id == board_id, boards.c.tenant_id == tenant_id)
            .values(last_seq=boards.c.last_seq + len(facts))
            .returning(boards.c.last_seq)
        )
    ).scalar_one()
    state = await _load_state(conn, tenant_id, board_id)
    recorded_at = datetime.now(UTC)
    steps: list[BoardStep] = []
    for offset, fact in enumerate(facts):
        seq = last_seq - len(facts) + offset + 1
        after = projection.apply(state, fact)
        tile_changes = projection.changed_tiles(state, after)
        decision_changes = projection.changed_decisions(state, after)
        event_occurred_at = _event_occurred_at(fact, occurred_at, recorded_at)
        event_values: dict[str, Any] = {}
        if isinstance(fact, TransitionProposed):
            event_values["id"] = fact.transition_id
        await conn.execute(
            events.insert().values(
                **event_values,
                tenant_id=tenant_id,
                board_id=board_id,
                seq=seq,
                type=fact.type,
                decision_id=_event_decision_id(fact),
                occurred_at=event_occurred_at,
                recorded_at=recorded_at,
                payload=fact.model_dump(mode="json", exclude={"type"}),
                actor=actor,
            )
        )
        await _save_tiles(conn, tenant_id, board_id, tile_changes)
        await _save_decisions(conn, tenant_id, board_id, state, decision_changes)
        if after.status != state.status or after.time_zero != state.time_zero:
            await conn.execute(
                update(boards)
                .where(boards.c.id == board_id, boards.c.tenant_id == tenant_id)
                .values(status=after.status, time_zero=after.time_zero)
            )
        steps.append(
            BoardStep(
                seq=seq,
                type=fact.type,
                occurred_at=event_occurred_at,
                changed_decisions=decision_changes,
                changed_tiles=tile_changes,
            )
        )
        state = after
    return steps


async def load(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    until: int | None = None,
) -> list[StoredEvent]:
    query = (
        select(
            events.c.seq,
            events.c.type,
            events.c.occurred_at,
            events.c.recorded_at,
            events.c.payload,
            events.c.actor,
        )
        .where(events.c.tenant_id == tenant_id, events.c.board_id == board_id)
        .order_by(events.c.seq)
    )
    if until is not None:
        query = query.where(events.c.seq <= until)
    rows = (await conn.execute(query)).mappings().all()
    return [
        StoredEvent(
            seq=row["seq"],
            occurred_at=row["occurred_at"],
            recorded_at=row["recorded_at"],
            actor=row["actor"],
            fact=_FACT_ADAPTER.validate_python({"type": row["type"], **row["payload"]}),
        )
        for row in rows
    ]
