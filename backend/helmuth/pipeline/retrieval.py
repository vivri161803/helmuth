from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.config import get_settings
from helmuth.db.tables import decisions


@dataclass(frozen=True)
class Candidate:
    decision_id: UUID
    statement: str
    similarity: float


async def candidates(
    conn: AsyncConnection, tenant_id: UUID, board_id: UUID, vector: Sequence[float]
) -> list[Candidate]:
    distance = decisions.c.embedding.cosine_distance(list(vector)).label("distance")
    rows = await conn.execute(
        select(decisions.c.id, decisions.c.statement, distance)
        .where(
            decisions.c.tenant_id == tenant_id,
            decisions.c.board_id == board_id,
            decisions.c.dismissed_at.is_(None),
            decisions.c.embedding.is_not(None),
        )
        .order_by(distance)
        .limit(get_settings().retrieval_top_k)
    )
    return [
        Candidate(decision_id=row.id, statement=row.statement, similarity=1.0 - float(row.distance))
        for row in rows
    ]
