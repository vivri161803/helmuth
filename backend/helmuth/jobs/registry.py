from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine

from helmuth.db.engine import connect
from helmuth.db.tables import jobs


class JobFailed(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class JobRun:
    engine: AsyncEngine
    job_id: UUID
    tenant_id: UUID
    board_id: UUID | None
    type: str
    phase: str | None
    params: dict[str, Any]
    tokens: dict[str, str] = field(default_factory=dict)

    async def report(self, phase: str | None = None, progress: int | None = None) -> None:
        values: dict[str, Any] = {"heartbeat_at": datetime.now(UTC)}
        if phase is not None:
            values["phase"] = phase
            self.phase = phase
        if progress is not None:
            values["progress"] = max(0, min(100, progress))
        async with connect(self.engine) as conn:
            await conn.execute(update(jobs).where(jobs.c.id == self.job_id).values(**values))


JobHandler = Callable[[JobRun], Awaitable[dict[str, Any] | None]]

JOB_HANDLERS: dict[str, JobHandler] = {}


def job_handler(job_type: str) -> Callable[[JobHandler], JobHandler]:
    def register(handler: JobHandler) -> JobHandler:
        JOB_HANDLERS[job_type] = handler
        return handler

    return register
