from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from helmuth.api import board, health, setup
from helmuth.api.errors import install_error_handlers
from helmuth.db.engine import create_engine


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.engine = create_engine()
    try:
        yield
    finally:
        await application.state.engine.dispose()


def create_app() -> FastAPI:
    application = FastAPI(title="Helmuth", version="0.1.0", lifespan=lifespan)
    install_error_handlers(application)
    application.include_router(health.router)
    application.include_router(board.router)
    application.include_router(setup.router)
    return application


app = create_app()
