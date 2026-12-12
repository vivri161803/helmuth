from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from helmuth.config import get_settings
from helmuth.db.engine import connect
from helmuth.db.tables import spend, spend_global


class BudgetExceeded(Exception):
    def __init__(self, message: str = "Daily model spending limit reached") -> None:
        super().__init__(message)


@dataclass(frozen=True)
class BudgetScope:
    engine: AsyncEngine
    tenant_id: UUID


_scope: ContextVar[BudgetScope | None] = ContextVar("budget_scope", default=None)


def _today() -> object:
    return datetime.now(UTC).date()


@asynccontextmanager
async def scope(engine: AsyncEngine, tenant_id: UUID) -> AsyncIterator[None]:
    token = _scope.set(BudgetScope(engine=engine, tenant_id=tenant_id))
    try:
        yield
    finally:
        _scope.reset(token)


def current_scope() -> BudgetScope:
    active = _scope.get()
    if active is None:
        raise RuntimeError("model call outside a budget scope")
    return active


async def check(conn: AsyncConnection, tenant_id: UUID) -> None:
    settings = get_settings()
    today = _today()
    tenant_usd = (
        await conn.execute(
            select(func.coalesce(func.sum(spend.c.usd), 0)).where(
                spend.c.tenant_id == tenant_id, spend.c.day == today
            )
        )
    ).scalar_one()
    global_usd = (
        await conn.execute(
            select(func.coalesce(func.sum(spend_global.c.usd), 0)).where(
                spend_global.c.day == today
            )
        )
    ).scalar_one()
    if Decimal(tenant_usd) >= Decimal(str(settings.tenant_daily_budget_usd)):
        raise BudgetExceeded()
    if Decimal(global_usd) >= Decimal(str(settings.global_daily_budget_usd)):
        raise BudgetExceeded()


@dataclass(frozen=True)
class BudgetStatus:
    tenant_limit_usd: Decimal
    global_limit_usd: Decimal
    tenant_spent_usd: Decimal
    exhausted: Literal["tenant", "global"] | None
    resets_at: datetime


def next_reset(now: datetime | None = None) -> datetime:
    current = now or datetime.now(UTC)
    return datetime.combine(current.date() + timedelta(days=1), time(), tzinfo=UTC)


async def tenant_spend_today(conn: AsyncConnection, tenant_id: UUID) -> Decimal:
    total = (
        await conn.execute(
            select(func.coalesce(func.sum(spend.c.usd), 0)).where(
                spend.c.tenant_id == tenant_id, spend.c.day == _today()
            )
        )
    ).scalar_one()
    return Decimal(total)


async def status(conn: AsyncConnection, tenant_id: UUID) -> BudgetStatus:
    settings = get_settings()
    tenant_limit = Decimal(str(settings.tenant_daily_budget_usd))
    global_limit = Decimal(str(settings.global_daily_budget_usd))
    tenant_spent = await tenant_spend_today(conn, tenant_id)
    exhausted: Literal["tenant", "global"] | None = None
    if tenant_spent >= tenant_limit:
        exhausted = "tenant"
    elif await global_spend_today(conn) >= global_limit:
        exhausted = "global"
    return BudgetStatus(tenant_limit, global_limit, tenant_spent, exhausted, next_reset())


async def global_spend_today(conn: AsyncConnection) -> Decimal:
    total = (
        await conn.execute(
            select(func.coalesce(func.sum(spend_global.c.usd), 0)).where(
                spend_global.c.day == _today()
            )
        )
    ).scalar_one()
    return Decimal(total)


async def global_warning(conn: AsyncConnection) -> bool:
    half = Decimal(str(get_settings().global_daily_budget_usd)) / 2
    return await global_spend_today(conn) >= half


async def check_current() -> None:
    active = current_scope()
    async with connect(active.engine) as conn:
        await check(conn, active.tenant_id)


async def charge(tenant_id: UUID, usd: float, engine: AsyncEngine) -> None:
    if usd <= 0:
        return
    amount = Decimal(str(usd))
    today = _today()
    async with connect(engine) as conn:
        per_tenant = insert(spend).values(tenant_id=tenant_id, day=today, usd=amount)
        await conn.execute(
            per_tenant.on_conflict_do_update(
                index_elements=[spend.c.tenant_id, spend.c.day],
                set_={"usd": spend.c.usd + per_tenant.excluded.usd},
            )
        )
        overall = insert(spend_global).values(day=today, usd=amount)
        await conn.execute(
            overall.on_conflict_do_update(
                index_elements=[spend_global.c.day],
                set_={"usd": spend_global.c.usd + overall.excluded.usd},
            )
        )


async def charge_current(usd: float) -> None:
    active = current_scope()
    await charge(active.tenant_id, usd, active.engine)
