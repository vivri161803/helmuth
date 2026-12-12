from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from helmuth.db.engine import connect
from helmuth.db.tables import jobs

SINGLE_RUN_TYPES = {"replay", "build_baseline", "load_demo"}

_job_tokens: dict[UUID, dict[str, str]] = {}
_enqueue_listeners: list[Callable[[], None]] = []


def on_enqueue(listener: Callable[[], None]) -> Callable[[], None]:
    _enqueue_listeners.append(listener)

    def remove() -> None:
        if listener in _enqueue_listeners:
            _enqueue_listeners.remove(listener)

    return remove


def announce() -> None:
    for listener in list(_enqueue_listeners):
        listener()


def tokens_for(job_id: UUID) -> dict[str, str]:
    return dict(_job_tokens.get(job_id, {}))


def forget_tokens(job_id: UUID) -> None:
    _job_tokens.pop(job_id, None)


async def _active_job(conn: AsyncConnection, tenant_id: UUID, job_type: str) -> UUID | None:
    statuses = ("queued", "running") if job_type in SINGLE_RUN_TYPES else ("queued",)
    found: UUID | None = (
        await conn.execute(
            select(jobs.c.id)
            .where(
                jobs.c.tenant_id == tenant_id,
                jobs.c.type == job_type,
                jobs.c.status.in_(statuses),
            )
            .order_by(jobs.c.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    return found


async def enqueue(
    engine: AsyncEngine,
    tenant_id: UUID,
    board_id: UUID | None,
    job_type: str,
    params: dict[str, Any] | None = None,
    tokens: dict[str, str] | None = None,
) -> UUID:
    try:
        async with connect(engine) as conn:
            existing = await _active_job(conn, tenant_id, job_type)
            if existing is not None:
                return existing
            job_id: UUID = (
                await conn.execute(
                    jobs.insert()
                    .values(
                        tenant_id=tenant_id,
                        board_id=board_id,
                        type=job_type,
                        status="queued",
                        params=params or {},
                    )
                    .returning(jobs.c.id)
                )
            ).scalar_one()
            if tokens:
                _job_tokens[job_id] = dict(tokens)
    except IntegrityError:
        async with connect(engine) as conn:
            existing = await _active_job(conn, tenant_id, job_type)
        if existing is None:
            raise
        return existing
    announce()
    return job_id
