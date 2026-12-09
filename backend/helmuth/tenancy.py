from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from helmuth.api.errors import ApiError
from helmuth.auth.fit import InvalidFit, InvocationContext, verify_fit
from helmuth.db.engine import connect
from helmuth.db.tables import account_refs, boards, tenants


@dataclass(frozen=True)
class RequestContext:
    invocation: InvocationContext
    tenant_id: UUID
    engine: AsyncEngine


async def upsert_tenant(conn: AsyncConnection, invocation: InvocationContext) -> UUID:
    now = datetime.now(UTC)
    values: dict[str, Any] = {
        "installation_id": invocation.installation_id,
        "site_url": invocation.site_url,
        "api_base_url": invocation.api_base_url,
        "app_id": invocation.app_uuid,
        "environment_id": invocation.environment_id,
        "last_seen_at": now,
    }
    statement = insert(tenants).values(**values)
    updated = {key: statement.excluded[key] for key in values if key != "installation_id"}
    if invocation.site_url is None:
        updated.pop("site_url")
    upsert = statement.on_conflict_do_update(
        index_elements=[tenants.c.installation_id], set_=updated
    ).returning(tenants.c.id)
    tenant_id: UUID = (await conn.execute(upsert)).scalar_one()
    if invocation.account_id:
        account = insert(account_refs).values(
            tenant_id=tenant_id, account_id=invocation.account_id, last_seen_at=now
        )
        await conn.execute(
            account.on_conflict_do_update(
                index_elements=[account_refs.c.tenant_id, account_refs.c.account_id],
                set_={"last_seen_at": account.excluded.last_seen_at},
            )
        )
    return tenant_id


async def find_board(conn: AsyncConnection, tenant_id: UUID) -> dict[str, Any] | None:
    row = (
        (await conn.execute(select(boards).where(boards.c.tenant_id == tenant_id)))
        .mappings()
        .first()
    )
    return dict(row) if row else None


async def require_context(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    x_forge_oauth_system: Annotated[str | None, Header()] = None,
    x_forge_oauth_user: Annotated[str | None, Header()] = None,
) -> RequestContext:
    try:
        invocation = await verify_fit(authorization, x_forge_oauth_system, x_forge_oauth_user)
    except InvalidFit as error:
        raise ApiError(401, "invalid_fit", "Invalid Forge invocation token") from error
    engine: AsyncEngine = request.app.state.engine
    async with connect(engine) as conn:
        tenant_id = await upsert_tenant(conn, invocation)
    return RequestContext(invocation=invocation, tenant_id=tenant_id, engine=engine)


Context = Annotated[RequestContext, Depends(require_context)]
