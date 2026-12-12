from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Table, Text, cast, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from helmuth.db.engine import connect
from helmuth.db.tables import (
    account_refs,
    events,
    labeled_examples,
    link_map,
    raw_events,
    tenants,
)
from helmuth.ingest.atlassian import ATLASSIAN_API, request_json

REPORT_URL = f"{ATLASSIAN_API}/app/report-accounts/"
BATCH_SIZE = 90
REPORT_INTERVAL = timedelta(days=7)
DELETED_ACCOUNT = "deleted-account"


def _updated_at(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _scrub(value: Any, account: str) -> Any:
    if isinstance(value, str):
        return value.replace(account, DELETED_ACCOUNT)
    if isinstance(value, list):
        return [_scrub(item, account) for item in value]
    if isinstance(value, dict):
        return {_scrub(key, account): _scrub(item, account) for key, item in value.items()}
    return value


async def is_due(engine: AsyncEngine, tenant_id: UUID, now: datetime | None = None) -> bool:
    async with connect(engine) as conn:
        reported_at: datetime | None = (
            await conn.execute(
                select(tenants.c.personal_data_reported_at).where(tenants.c.id == tenant_id)
            )
        ).scalar_one_or_none()
    return reported_at is None or reported_at < (now or datetime.now(UTC)) - REPORT_INTERVAL


async def _known_accounts(engine: AsyncEngine, tenant_id: UUID) -> list[dict[str, str]]:
    updated = func.coalesce(account_refs.c.last_seen_at, account_refs.c.created_at)
    async with connect(engine) as conn:
        rows = (
            await conn.execute(
                select(account_refs.c.account_id, updated.label("updated"))
                .where(account_refs.c.tenant_id == tenant_id, account_refs.c.closed_at.is_(None))
                .order_by(account_refs.c.account_id)
            )
        ).all()
    return [{"accountId": row.account_id, "updatedAt": _updated_at(row.updated)} for row in rows]


async def _closed_accounts(accounts: list[dict[str, str]], user_token: str) -> list[str]:
    closed: list[str] = []
    for start in range(0, len(accounts), BATCH_SIZE):
        batch = accounts[start : start + BATCH_SIZE]
        sent = {item["accountId"] for item in batch}
        answer = await request_json("POST", REPORT_URL, user_token, body={"accounts": batch})
        for item in (answer or {}).get("accounts") or []:
            account = item.get("accountId")
            if item.get("status") == "closed" and account in sent:
                closed.append(account)
    return closed


async def _scrub_payloads(
    conn: AsyncConnection, table: Table, tenant_id: UUID, account: str
) -> None:
    rows = (
        await conn.execute(
            select(table.c.id, table.c.payload).where(
                table.c.tenant_id == tenant_id,
                func.strpos(cast(table.c.payload, Text), account) > 0,
            )
        )
    ).all()
    for row in rows:
        await conn.execute(
            update(table).where(table.c.id == row.id).values(payload=_scrub(row.payload, account))
        )


async def _scrub_actor(conn: AsyncConnection, table: Table, tenant_id: UUID, account: str) -> None:
    await conn.execute(
        update(table)
        .where(table.c.tenant_id == tenant_id, table.c.actor == account)
        .values(actor=DELETED_ACCOUNT)
    )


async def _scrub_links(conn: AsyncConnection, tenant_id: UUID, account: str) -> None:
    rows = (
        await conn.execute(
            select(link_map).where(
                link_map.c.tenant_id == tenant_id,
                or_(
                    func.strpos(link_map.c.from_ref, account) > 0,
                    func.strpos(link_map.c.to_ref, account) > 0,
                ),
            )
        )
    ).all()
    for row in rows:
        from_ref = _scrub(row.from_ref, account)
        to_ref = _scrub(row.to_ref, account)
        twin = (
            await conn.execute(
                select(link_map.c.id).where(
                    link_map.c.board_id == row.board_id,
                    link_map.c.from_ref == from_ref,
                    link_map.c.to_ref == to_ref,
                    link_map.c.relation == row.relation,
                )
            )
        ).scalar_one_or_none()
        if twin is None:
            await conn.execute(
                update(link_map)
                .where(link_map.c.id == row.id)
                .values(from_ref=from_ref, to_ref=to_ref)
            )
        else:
            await conn.execute(delete(link_map).where(link_map.c.id == row.id))


async def _anonymize(
    conn: AsyncConnection, tenant_id: UUID, account: str, closed_at: datetime
) -> None:
    await _scrub_actor(conn, events, tenant_id, account)
    await _scrub_actor(conn, labeled_examples, tenant_id, account)
    await _scrub_payloads(conn, events, tenant_id, account)
    await _scrub_payloads(conn, raw_events, tenant_id, account)
    await _scrub_links(conn, tenant_id, account)
    await conn.execute(
        update(account_refs)
        .where(account_refs.c.tenant_id == tenant_id, account_refs.c.account_id == account)
        .values(closed_at=closed_at)
    )


async def report(engine: AsyncEngine, tenant_id: UUID, user_token: str) -> list[str]:
    started = datetime.now(UTC)
    closed = await _closed_accounts(await _known_accounts(engine, tenant_id), user_token)
    async with connect(engine) as conn:
        for account in closed:
            await _anonymize(conn, tenant_id, account, started)
        await conn.execute(
            update(tenants)
            .where(tenants.c.id == tenant_id)
            .values(personal_data_reported_at=started)
        )
    return closed
