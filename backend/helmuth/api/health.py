from typing import Annotated, Literal

from fastapi import APIRouter, Header
from pydantic import BaseModel

from helmuth.api.errors import ApiError
from helmuth.auth.fit import InvalidFit, verify_fit

router = APIRouter()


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
