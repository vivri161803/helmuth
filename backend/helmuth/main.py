from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from helmuth.api import health, probe
from helmuth.api.errors import install_error_handlers


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="Helmuth", version="0.1.0", lifespan=lifespan)
    install_error_handlers(application)
    application.include_router(health.router)
    application.include_router(probe.router)
    application.include_router(probe.uninstall_router)
    return application


app = create_app()
