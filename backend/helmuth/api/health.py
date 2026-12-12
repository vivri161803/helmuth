from typing import Annotated, Literal

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel

from helmuth.api.errors import ApiError
from helmuth.auth.fit import InvalidFit, verify_fit
from helmuth.db.engine import connect
from helmuth.models import budget

router = APIRouter()


class BudgetHealthResponse(BaseModel):
    status: Literal["ok", "warning"]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    fit: Literal["valid", "absent"]


@router.get("/health", response_model=HealthResponse)
async def health(
    authorization: Annotated[str | None, Header()] = None,
) -> HealthResponse:
    if authorization is None:
        return HealthResponse(status="ok", fit="absent")
    try:
        await verify_fit(authorization)
    except InvalidFit as error:
        raise ApiError(401, "invalid_fit", "Invalid Forge invocation token") from error
    return HealthResponse(status="ok", fit="valid")


@router.get("/health/budget", response_model=BudgetHealthResponse)
async def health_budget(request: Request) -> BudgetHealthResponse:
    async with connect(request.app.state.engine) as conn:
        warning = await budget.global_warning(conn)
    return BudgetHealthResponse(status="warning" if warning else "ok")
