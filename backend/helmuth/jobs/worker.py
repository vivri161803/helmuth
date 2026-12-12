import asyncio
import logging
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, exists, or_, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from helmuth.config import get_settings
from helmuth.db.engine import connect
from helmuth.db.tables import jobs, tenants
from helmuth.jobs import queue
from helmuth.jobs.purge_inactive import purge_daily
from helmuth.jobs.registry import JOB_HANDLERS, JobFailed, JobRun
from helmuth.models import budget
from helmuth.models.budget import BudgetExceeded
from helmuth.models.llm import ModelUnavailable

logger = logging.getLogger(__name__)

FALLBACK_POLL_SECONDS = 300.0
STALE_AFTER = timedelta(minutes=5)


async def recover_orphans(
    engine: AsyncEngine,
    stale_before: datetime | None = None,
    in_progress: frozenset[UUID] = frozenset(),
) -> None:
    running = jobs.c.status == "running"
    if stale_before is not None:
        running = and_(
            running, or_(jobs.c.heartbeat_at.is_(None), jobs.c.heartbeat_at < stale_before)
        )
    if in_progress:
        running = and_(running, jobs.c.id.not_in(in_progress))
    requeued = False
    async with connect(engine) as conn:
        orphans = (
            await conn.execute(
                select(jobs.c.id, jobs.c.type, jobs.c.phase, jobs.c.tenant_id).where(running)
            )
        ).all()
        for orphan in orphans:
            if orphan.phase == "download":
                await conn.execute(
                    update(jobs)
                    .where(jobs.c.id == orphan.id)
                    .values(status="failed", error="restart_during_download")
                )
                if orphan.type == "load_demo":
                    await conn.execute(
                        update(tenants)
                        .where(tenants.c.id == orphan.tenant_id)
                        .values(demo_loaded_on=None)
                    )
                queue.forget_tokens(orphan.id)
            else:
                await conn.execute(
                    update(jobs).where(jobs.c.id == orphan.id).values(status="queued")
                )
                requeued = True
    if requeued:
        queue.announce()


async def _claim(engine: AsyncEngine) -> dict[str, Any] | None:
    busy = jobs.alias("busy")
    async with connect(engine) as conn:
        row = (
            (
                await conn.execute(
                    select(jobs)
                    .where(
                        jobs.c.status == "queued",
                        ~exists().where(
                            busy.c.tenant_id == jobs.c.tenant_id, busy.c.status == "running"
                        ),
                    )
                    .order_by(jobs.c.created_at)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        now = datetime.now(UTC)
        await conn.execute(
            update(jobs)
            .where(jobs.c.id == row["id"])
            .values(status="running", started_at=now, heartbeat_at=now)
        )
        return dict(row)


async def _finish(
    engine: AsyncEngine, job_id: UUID, error: str | None, result: dict[str, Any] | None
) -> None:
    values: dict[str, Any] = {"heartbeat_at": datetime.now(UTC)}
    if error is None:
        values.update(status="done", progress=100, error=None, result=result)
    else:
        values.update(status="failed", error=error)
    async with connect(engine) as conn:
        await conn.execute(update(jobs).where(jobs.c.id == job_id).values(**values))


async def run_job(engine: AsyncEngine, job: dict[str, Any]) -> None:
    job_id: UUID = job["id"]
    handler = JOB_HANDLERS.get(job["type"])
    run = JobRun(
        engine=engine,
        job_id=job_id,
        tenant_id=job["tenant_id"],
        board_id=job["board_id"],
        type=job["type"],
        phase=job["phase"],
        params=job["params"] or {},
        tokens=queue.tokens_for(job_id),
    )
    error: str | None = None
    result: dict[str, Any] | None = None
    try:
        if handler is None:
            raise JobFailed("not_implemented")
        async with budget.scope(engine, run.tenant_id):
            result = await handler(run)
    except JobFailed as failure:
        error = failure.code
        logger.warning("job %s failed: %s (%r)", job_id, failure.code, failure.__cause__)
    except BudgetExceeded:
        error = "budget_exceeded"
    except ModelUnavailable:
        error = "model_unavailable"
    except Exception as failure:
        logger.error("job %s failed: %s", job_id, type(failure).__name__)
        error = "internal_error"
    finally:
        queue.forget_tokens(job_id)
    await _finish(engine, job_id, error, result)


class Worker:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine
        self.running: dict[asyncio.Task[None], UUID] = {}
        self.loop_task: asyncio.Task[None] | None = None
        self.purge_task: asyncio.Task[None] | None = None
        self.wake = asyncio.Event()
        self.stop_listening: Callable[[], None] | None = None

    async def start(self) -> None:
        loop = asyncio.get_running_loop()

        def wake_up() -> None:
            loop.call_soon_threadsafe(self.wake.set)

        self.stop_listening = queue.on_enqueue(wake_up)
        await recover_orphans(self.engine)
        self.loop_task = asyncio.create_task(self._loop())
        self.purge_task = asyncio.create_task(purge_daily(self.engine))

    async def stop(self) -> None:
        if self.stop_listening is not None:
            self.stop_listening()
            self.stop_listening = None
        background = [task for task in (self.loop_task, self.purge_task) if task]
        tasks = [*self.running, *background]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _loop(self) -> None:
        concurrency = get_settings().worker_concurrency
        while True:
            self.wake.clear()
            try:
                await recover_orphans(
                    self.engine,
                    datetime.now(UTC) - STALE_AFTER,
                    frozenset(self.running.values()),
                )
                while len(self.running) < concurrency:
                    job = await _claim(self.engine)
                    if job is None:
                        break
                    task = asyncio.create_task(run_job(self.engine, job))
                    self.running[task] = job["id"]
                    task.add_done_callback(self._forget)
            except Exception as failure:
                logger.error("worker loop error: %s", type(failure).__name__)
            with suppress(TimeoutError):
                await asyncio.wait_for(self.wake.wait(), FALLBACK_POLL_SECONDS)

    def _forget(self, task: asyncio.Task[None]) -> None:
        self.running.pop(task, None)
        self.wake.set()
