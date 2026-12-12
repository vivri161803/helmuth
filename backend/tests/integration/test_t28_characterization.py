import asyncio
import datetime as dt
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from helmuth.jobs import queue, worker
from helmuth.models import budget


def _tenant(pg: Any) -> str:
    return str(
        pg.rows(
            "INSERT INTO tenants (installation_id, api_base_url) "
            "VALUES (:i, 'https://api.atlassian.com/ex/jira/cloud-x') RETURNING id",
            i=f"install-{uuid.uuid4()}",
        )[0]["id"]
    )


def _running_job(pg: Any, tenant_id: str, heartbeat: dt.datetime) -> str:
    return str(
        pg.rows(
            "INSERT INTO jobs (tenant_id, type, status, phase, progress, started_at, "
            "heartbeat_at, params) VALUES (:t, 'replay', 'running', 'process', 50, :h, :h, "
            "CAST('{}' AS jsonb)) RETURNING id",
            t=tenant_id,
            h=heartbeat,
        )[0]["id"]
    )


def _status(pg: Any, job_id: str) -> str:
    return str(pg.rows("SELECT status FROM jobs WHERE id = :i", i=job_id)[0]["status"])


def _with_engine[T](pg: Any, action: Callable[[AsyncEngine], Awaitable[T]]) -> T:
    async def run() -> T:
        engine = create_async_engine(pg.url)
        try:
            return await action(engine)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def test_caratterizzazione_recover_orphans_rimette_in_coda_solo_i_job_fermi_da_troppo(pg):
    tenant = _tenant(pg)
    now = dt.datetime.now(dt.UTC)
    stale = _running_job(pg, tenant, now - dt.timedelta(minutes=10))
    fresh = _running_job(pg, _tenant(pg), now)
    owned = _running_job(pg, _tenant(pg), now - dt.timedelta(minutes=10))

    _with_engine(
        pg,
        lambda engine: worker.recover_orphans(
            engine, now - worker.STALE_AFTER, frozenset({uuid.UUID(owned)})
        ),
    )

    assert _status(pg, stale) == "queued"
    assert _status(pg, fresh) == "running"
    assert _status(pg, owned) == "running"


def test_caratterizzazione_enqueue_riusa_il_job_attivo_dello_stesso_tipo(pg):
    tenant = uuid.UUID(_tenant(pg))

    async def twice(engine: AsyncEngine) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
        first = await queue.enqueue(engine, tenant, None, "replay")
        second = await queue.enqueue(engine, tenant, None, "replay")
        other = await queue.enqueue(engine, tenant, None, "reassign_tiles")
        return first, second, other

    first, second, other = _with_engine(pg, twice)

    assert first == second
    assert other != first
    assert pg.count("jobs") == 2


def _spend(pg: Any, tenant_id: str, usd: str, day: dt.date) -> None:
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) VALUES (:t, :d, CAST(:u AS numeric)) "
        "RETURNING tenant_id",
        t=tenant_id,
        d=day,
        u=usd,
    )
    pg.rows(
        "INSERT INTO spend_global (day, usd) VALUES (:d, CAST(:u AS numeric)) "
        "ON CONFLICT (day) DO UPDATE SET usd = spend_global.usd + EXCLUDED.usd RETURNING day",
        d=day,
        u=usd,
    )


def _check(pg: Any, tenant_id: str) -> None:
    async def run(engine: AsyncEngine) -> None:
        async with engine.begin() as conn:
            await budget.check(conn, uuid.UUID(tenant_id))

    _with_engine(pg, run)


def test_caratterizzazione_il_tetto_del_sito_letto_dalla_configurazione_ferma_i_modelli(
    pg, monkeypatch
):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "1.5")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "100")
    today = dt.datetime.now(dt.UTC).date()
    spent = _tenant(pg)
    below = _tenant(pg)
    _spend(pg, spent, "1.5", today)
    _spend(pg, below, "1.4", today)

    with pytest.raises(budget.BudgetExceeded):
        _check(pg, spent)
    _check(pg, below)


def test_caratterizzazione_il_tetto_globale_e_la_spesa_di_ieri(pg, monkeypatch):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "100")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "4")
    today = dt.datetime.now(dt.UTC).date()
    yesterday = today - dt.timedelta(days=1)
    first = _tenant(pg)
    second = _tenant(pg)
    _spend(pg, first, "50", yesterday)
    _spend(pg, first, "1", today)
    _check(pg, first)

    _spend(pg, second, "3", today)

    with pytest.raises(budget.BudgetExceeded):
        _check(pg, first)
