from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from helmuth.api import (
    baseline,
    board,
    decisions,
    health,
    jobs,
    lifecycle,
    realign,
    rovo,
    setup,
    sources,
    tiles,
    transitions,
)
from helmuth.api.errors import install_error_handlers
from helmuth.db.engine import create_engine
from helmuth.jobs import build_baseline as build_baseline_job
from helmuth.jobs import load_demo as load_demo_job
from helmuth.jobs import reassign_tiles as reassign_tiles_job
from helmuth.jobs import replay as replay_job
from helmuth.jobs.worker import Worker


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.engine = create_engine()
    worker = Worker(application.state.engine)
    await worker.start()
    try:
        yield
    finally:
        await worker.stop()
        await application.state.engine.dispose()


def create_app() -> FastAPI:
    application = FastAPI(title="Helmuth", version="0.1.0", lifespan=lifespan)
    install_error_handlers(application)
    application.include_router(health.router)
    application.include_router(board.router)
    application.include_router(setup.router)
    application.include_router(baseline.router)
    application.include_router(decisions.router)
    application.include_router(tiles.router)
    application.include_router(sources.router)
    application.include_router(transitions.router)
    application.include_router(realign.router)
    application.include_router(rovo.router)
    application.include_router(jobs.router)
    application.include_router(lifecycle.router)
    return application


JOB_MODULES = (build_baseline_job, load_demo_job, reassign_tiles_job, replay_job)

app = create_app()
