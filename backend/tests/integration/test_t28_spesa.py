import asyncio
import datetime as dt
import threading
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from helmuth.jobs import queue, registry, worker
from helmuth.models import budget


class _VirtualTimeLoop(asyncio.SelectorEventLoop):
    def __init__(self) -> None:
        super().__init__()
        self._offset = 0.0
        real_select = self._selector.select

        def select(timeout: float | None = None) -> Any:
            events = real_select(0)
            if events or timeout is None or timeout <= 0:
                return events
            events = real_select(0.05)
            if not events:
                self._offset += timeout
            return events

        self._selector.select = select  # type: ignore[method-assign]

    def time(self) -> float:
        return time.monotonic() + self._offset


def _run_virtual[T](pg: Any, action: Callable[[AsyncEngine], Awaitable[T]]) -> T:
    async def run() -> T:
        engine = create_async_engine(pg.url)
        try:
            return await action(engine)
        finally:
            await engine.dispose()

    with asyncio.Runner(loop_factory=_VirtualTimeLoop) as runner:
        return runner.run(run())


def _run_real[T](pg: Any, action: Callable[[AsyncEngine], Awaitable[T]]) -> T:
    async def run() -> T:
        engine = create_async_engine(pg.url)
        try:
            return await action(engine)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _tenant(pg: Any) -> str:
    return str(
        pg.rows(
            "INSERT INTO tenants (installation_id, api_base_url) "
            "VALUES (:i, 'https://api.atlassian.com/ex/jira/cloud-x') RETURNING id",
            i=f"install-{uuid.uuid4()}",
        )[0]["id"]
    )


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


def _today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def _default_budget(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    monkeypatch.delenv("TENANT_DAILY_BUDGET_USD", raising=False)
    monkeypatch.delenv("GLOBAL_DAILY_BUDGET_USD", raising=False)
    monkeypatch.chdir(tmp_path)


def _bursts(times: list[float]) -> list[float]:
    starts: list[float] = []
    last = 0.0
    for moment in sorted(times):
        if not starts or moment - last > 0.25:
            starts.append(moment)
        last = moment
    return starts


def _watch_statements(engine: AsyncEngine, times: list[float]) -> None:
    loop = asyncio.get_running_loop()

    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def record(*_: Any) -> None:
        times.append(loop.time())


def test_T28_A1_senza_job_il_worker_interroga_il_database_al_massimo_ogni_5_minuti(pg):
    times: list[float] = []

    async def scenario(engine: AsyncEngine) -> float:
        _watch_statements(engine, times)
        loop = asyncio.get_running_loop()
        started = loop.time()
        instance = worker.Worker(engine)
        await instance.start()
        await asyncio.sleep(600)
        await instance.stop()
        return started

    started = _run_virtual(pg, scenario)

    starts = _bursts([moment - started for moment in times])
    gaps = [later - earlier for earlier, later in zip(starts, starts[1:], strict=False)]
    assert len(starts) <= 3, starts
    assert all(gap >= 299 for gap in gaps), gaps


@pytest.mark.parametrize("job_type", ["load_demo", "build_baseline", "replay", "reassign_tiles"])
def test_T28_A2_la_richiesta_che_crea_un_job_sveglia_il_worker_entro_2_secondi(
    pg, monkeypatch, job_type
):
    tenant = uuid.UUID(_tenant(pg))
    started_at: list[float] = []
    times: list[float] = []

    async def handler(run: registry.JobRun) -> dict[str, Any] | None:
        started_at.append(asyncio.get_running_loop().time())
        return None

    monkeypatch.setitem(registry.JOB_HANDLERS, job_type, handler)

    async def scenario(engine: AsyncEngine) -> tuple[float, float, int]:
        _watch_statements(engine, times)
        loop = asyncio.get_running_loop()
        begin = loop.time()
        instance = worker.Worker(engine)
        await instance.start()
        await asyncio.sleep(120)
        idle_bursts = len(_bursts([moment - begin for moment in times]))
        requested = loop.time()
        await queue.enqueue(engine, tenant, None, job_type)
        for _ in range(600):
            if started_at:
                break
            await asyncio.sleep(0.5)
        await instance.stop()
        started = started_at[0] if started_at else float("inf")
        return requested, started, idle_bursts

    requested, started, idle_bursts = _run_virtual(pg, scenario)

    assert idle_bursts <= 2, idle_bursts
    assert started - requested <= 2.0


def _insert_running(pg: Any, phase: str) -> str:
    tenant = _tenant(pg)
    return str(
        pg.rows(
            "INSERT INTO jobs (tenant_id, type, status, phase, progress, started_at, "
            "heartbeat_at, params) VALUES (:t, 'replay', 'running', :p, 50, now(), now(), "
            "CAST('{}' AS jsonb)) RETURNING id",
            t=tenant,
            p=phase,
        )[0]["id"]
    )


def _wait_for_status(pg: Any, job_id: str, statuses: tuple[str, ...]) -> dict[str, Any]:
    deadline = time.monotonic() + 15
    row: dict[str, Any] = {}
    while time.monotonic() < deadline:
        row = pg.rows("SELECT status, error FROM jobs WHERE id = :i", i=job_id)[0]
        if row["status"] in statuses:
            return row
        time.sleep(0.1)
    return row


def _restart_backend(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    from helmuth.main import create_app

    return TestClient(create_app())


def test_T28_A3_il_job_a_meta_riparte_al_riavvio_senza_nuove_richieste(pg, monkeypatch):
    orphan = _insert_running(pg, "process")
    resumed = threading.Event()

    async def handler(run: registry.JobRun) -> dict[str, Any] | None:
        resumed.set()
        return None

    import helmuth.main  # noqa: F401

    monkeypatch.setitem(registry.JOB_HANDLERS, "replay", handler)

    with _restart_backend(monkeypatch):
        row = _wait_for_status(pg, orphan, ("done", "failed"))

    assert resumed.is_set()
    assert row["status"] == "done", row


def test_T28_A3_il_job_interrotto_durante_il_download_si_chiude_con_errore_al_riavvio(
    pg, monkeypatch
):
    orphan = _insert_running(pg, "download")

    with _restart_backend(monkeypatch):
        row = _wait_for_status(pg, orphan, ("failed", "done"))

    assert row["status"] == "failed"
    assert row["error"] == "restart_during_download"


def _run_budgeted_job(pg: Any, monkeypatch: pytest.MonkeyPatch, tenant: str) -> dict[str, Any]:
    async def handler(run: registry.JobRun) -> dict[str, Any] | None:
        await budget.check_current()
        return None

    monkeypatch.setitem(registry.JOB_HANDLERS, "replay", handler)

    async def scenario(engine: AsyncEngine) -> uuid.UUID:
        instance = worker.Worker(engine)
        await instance.start()
        job_id = await queue.enqueue(engine, uuid.UUID(tenant), None, "replay")
        for _ in range(100):
            await asyncio.sleep(0.1)
            rows = pg.rows("SELECT status FROM jobs WHERE id = :i", i=job_id)
            if rows[0]["status"] in ("done", "failed"):
                break
        await instance.stop()
        return job_id

    job_id = _run_real(pg, scenario)
    return pg.rows("SELECT status, error FROM jobs WHERE id = :i", i=job_id)[0]


def test_T28_A4_il_sito_che_ha_speso_50_centesimi_si_ferma_con_budget_exceeded(
    pg, monkeypatch, tmp_path
):
    _default_budget(monkeypatch, tmp_path)
    tenant = _tenant(pg)
    _spend(pg, tenant, "0.50", _today())

    row = _run_budgeted_job(pg, monkeypatch, tenant)

    assert row["status"] == "failed"
    assert row["error"] == "budget_exceeded"


def test_T28_A4_il_sito_sotto_il_tetto_continua(pg, monkeypatch, tmp_path):
    _default_budget(monkeypatch, tmp_path)
    tenant = _tenant(pg)
    _spend(pg, tenant, "0.49", _today())

    row = _run_budgeted_job(pg, monkeypatch, tenant)

    assert row["status"] == "done", row


def test_T28_A4_tutti_i_siti_insieme_a_2_dollari_fermano_il_job_successivo(
    pg, monkeypatch, tmp_path
):
    _default_budget(monkeypatch, tmp_path)
    for _ in range(4):
        _spend(pg, _tenant(pg), "0.50", _today())
    fresh = _tenant(pg)

    row = _run_budgeted_job(pg, monkeypatch, fresh)

    assert row["status"] == "failed"
    assert row["error"] == "budget_exceeded"


def test_T28_A4_dopo_la_mezzanotte_utc_lo_stesso_sito_riparte(pg, monkeypatch, tmp_path):
    _default_budget(monkeypatch, tmp_path)
    tenant = _tenant(pg)
    _spend(pg, tenant, "0.50", _today() - dt.timedelta(days=1))

    row = _run_budgeted_job(pg, monkeypatch, tenant)

    assert row["status"] == "done", row


def _health_budget(pg: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Any, usd: str) -> Any:
    _default_budget(monkeypatch, tmp_path)
    if usd != "0":
        _spend(pg, _tenant(pg), usd, _today())
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    from helmuth.main import create_app

    with TestClient(create_app()) as client:
        return client.get("/health/budget")


def test_T28_A4_health_budget_e_ok_sotto_un_dollaro_di_spesa_globale(pg, monkeypatch, tmp_path):
    response = _health_budget(pg, monkeypatch, tmp_path, "0.90")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_T28_A4_health_budget_passa_a_warning_sopra_un_dollaro(pg, monkeypatch, tmp_path):
    response = _health_budget(pg, monkeypatch, tmp_path, "1.30")

    assert response.status_code == 200
    assert response.json()["status"] == "warning"
    assert "1.3" not in response.text
