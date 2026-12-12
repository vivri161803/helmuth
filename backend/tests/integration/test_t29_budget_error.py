import asyncio
import datetime as dt
import json
import uuid
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from helmuth.api.errors import install_error_handlers
from helmuth.models import budget


def _tenant(pg: Any) -> uuid.UUID:
    return pg.rows(
        "INSERT INTO tenants (installation_id, api_base_url) "
        "VALUES (:i, 'https://api.atlassian.com/ex/jira/cloud-x') RETURNING id",
        i=f"install-{uuid.uuid4()}",
    )[0]["id"]


def _spend(pg: Any, tenant: uuid.UUID, usd: str) -> None:
    today = dt.datetime.now(dt.UTC).date()
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) VALUES (:t, :d, CAST(:u AS numeric)) "
        "RETURNING tenant_id",
        t=tenant,
        d=today,
        u=usd,
    )
    pg.rows(
        "INSERT INTO spend_global (day, usd) VALUES (:d, CAST(:u AS numeric)) "
        "ON CONFLICT (day) DO UPDATE SET usd = spend_global.usd + EXCLUDED.usd RETURNING day",
        d=today,
        u=usd,
    )


def _limit_reached(pg: Any, tenant: uuid.UUID) -> budget.BudgetExceeded:
    async def run() -> budget.BudgetExceeded:
        engine = create_async_engine(pg.url)
        try:
            async with engine.begin() as conn:
                with pytest.raises(budget.BudgetExceeded) as raised:
                    await budget.check(conn, tenant)
                return raised.value
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _response_body(error: budget.BudgetExceeded) -> dict[str, Any]:
    from fastapi import FastAPI

    app = FastAPI()
    install_error_handlers(app)
    handler = app.exception_handlers[budget.BudgetExceeded]
    response = asyncio.run(handler(None, error))
    return json.loads(response.body)


def test_T29_A3_il_429_dice_che_e_finito_il_limite_del_sito(pg, monkeypatch):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "1")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "100")
    tenant = _tenant(pg)
    _spend(pg, tenant, "1")

    body = _response_body(_limit_reached(pg, tenant))

    assert body["error"] == "budget_exceeded"
    assert body["detail"] == {"limit": "tenant"}


def test_T29_A3_il_429_dice_che_e_finito_il_limite_di_tutti_i_siti(pg, monkeypatch):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "100")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "1")
    tenant = _tenant(pg)
    _spend(pg, _tenant(pg), "1")

    body = _response_body(_limit_reached(pg, tenant))

    assert body["detail"] == {"limit": "global"}
