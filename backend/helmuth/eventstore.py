from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.db.tables import boards, events, tiles
from helmuth.domain import projection
from helmuth.domain.models import BoardState, BoardStep, Fact, Tile


async def _load_state(conn: AsyncConnection, board_id: UUID) -> BoardState:
    board = (
        await conn.execute(
            select(boards.c.jira_project_key, boards.c.status).where(boards.c.id == board_id)
        )
    ).one()
    rows = (await conn.execute(select(tiles).where(tiles.c.board_id == board_id))).mappings()
    loaded = {row["id"]: Tile.model_validate(dict(row)) for row in rows}
    return BoardState(jira_project_key=board.jira_project_key, status=board.status, tiles=loaded)


async def _save_tiles(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, changed: Sequence[Tile]
) -> None:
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


async def append(
    conn: AsyncConnection,
    tenant_id: UUID,
    board_id: UUID,
    facts: Sequence[Fact],
    actor: str,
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
    state = await _load_state(conn, board_id)
    recorded_at = datetime.now(UTC)
    steps: list[BoardStep] = []
    for offset, fact in enumerate(facts):
        seq = last_seq - len(facts) + offset + 1
        after = projection.apply(state, fact)
        changed = projection.changed_tiles(state, after)
        await conn.execute(
            events.insert().values(
                tenant_id=tenant_id,
                board_id=board_id,
                seq=seq,
                type=fact.type,
                occurred_at=recorded_at,
                recorded_at=recorded_at,
                payload=fact.model_dump(mode="json", exclude={"type"}),
                actor=actor,
            )
        )
        await _save_tiles(conn, tenant_id, board_id, changed)
        steps.append(
            BoardStep(seq=seq, type=fact.type, occurred_at=recorded_at, changed_tiles=changed)
        )
        state = after
    return steps
