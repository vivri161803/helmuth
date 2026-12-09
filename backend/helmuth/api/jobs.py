from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from helmuth.api.errors import ApiError
from helmuth.db.engine import connect
from helmuth.db.tables import jobs
from helmuth.services import board_admin
from helmuth.tenancy import Context

router = APIRouter(prefix="/api")


class JobResponse(BaseModel):
    id: UUID
    type: str
    status: str
    phase: str | None
    progress: int
    error: str | None
    result: dict[str, Any] | None


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: UUID, ctx: Context) -> JobResponse:
    async with connect(ctx.engine) as conn:
        row = (
            (
                await conn.execute(
                    select(jobs).where(jobs.c.id == job_id, jobs.c.tenant_id == ctx.tenant_id)
                )
            )
            .mappings()
            .first()
        )
    if row is None:
        raise ApiError(404, "not_found", "Job not found")
    return JobResponse.model_validate(dict(row))


class RefreshResponse(BaseModel):
    job_id: UUID


@router.post("/refresh", response_model=RefreshResponse)
async def refresh(ctx: Context) -> RefreshResponse:
    return RefreshResponse(job_id=await board_admin.refresh(ctx))
