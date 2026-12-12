from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine

from helmuth.api.errors import ApiError
from helmuth.auth.fit import InvalidFit, verify_fit
from helmuth.db.engine import connect
from helmuth.db.tables import tenants

router = APIRouter(prefix="/forge")


@router.post("/uninstalled", status_code=204)
async def uninstalled(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Response:
    try:
        invocation = await verify_fit(authorization)
    except InvalidFit as error:
        raise ApiError(401, "invalid_fit", "Invalid Forge invocation token") from error
    engine: AsyncEngine = request.app.state.engine
    async with connect(engine) as conn:
        await conn.execute(
            delete(tenants).where(tenants.c.installation_id == invocation.installation_id)
        )
    return Response(status_code=204)
