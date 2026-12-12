import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func
from sqlalchemy.ext.asyncio import AsyncEngine

from helmuth.config import get_settings
from helmuth.db.engine import connect
from helmuth.db.tables import tenants

logger = logging.getLogger(__name__)

INACTIVE_AFTER = timedelta(days=30)
PURGE_EVERY_SECONDS = 24 * 60 * 60


async def purge_inactive(engine: AsyncEngine, now: datetime | None = None) -> int:
    if not get_settings().purge_inactive_enabled:
        return 0
    cutoff = (now or datetime.now(UTC)) - INACTIVE_AFTER
    last_activity = func.coalesce(tenants.c.last_seen_at, tenants.c.created_at)
    async with connect(engine) as conn:
        purged = (
            await conn.execute(
                delete(tenants).where(last_activity < cutoff).returning(tenants.c.id)
            )
        ).all()
    return len(purged)


async def purge_daily(engine: AsyncEngine) -> None:
    while True:
        try:
            purged = await purge_inactive(engine)
            if purged:
                logger.info("purged %d inactive sites", purged)
        except Exception as failure:
            logger.error("inactive site purge failed: %s", type(failure).__name__)
        await asyncio.sleep(PURGE_EVERY_SECONDS)
