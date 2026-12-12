import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from helmuth.models.budget import BudgetExceeded
from helmuth.models.llm import ModelUnavailable

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, detail: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.detail = detail


def error_body(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"error": code, "message": message, "detail": detail}


async def _handle_api_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    body = error_body(exc.code, exc.message, exc.detail)
    return JSONResponse(status_code=exc.status, content=body)


async def _handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    fields = [
        {"loc": [str(part) for part in error.get("loc", ())], "msg": str(error.get("msg", ""))}
        for error in exc.errors()
    ]
    body = error_body("validation_error", "Invalid request", fields)
    return JSONResponse(status_code=422, content=body)


async def _handle_budget_exceeded(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, BudgetExceeded)
    body = error_body(
        "budget_exceeded",
        "The daily model spending limit has been reached",
        {"limit": exc.limit} if exc.limit else None,
    )
    return JSONResponse(status_code=429, content=body)


async def _handle_model_unavailable(_: Request, exc: Exception) -> JSONResponse:
    body = error_body("upstream_error", "The model provider did not answer")
    return JSONResponse(status_code=502, content=body)


async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled error: %s", type(exc).__name__)
    body = error_body("internal_error", "Unexpected error")
    return JSONResponse(status_code=500, content=body)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _handle_api_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(BudgetExceeded, _handle_budget_exceeded)
    app.add_exception_handler(ModelUnavailable, _handle_model_unavailable)
    app.add_exception_handler(Exception, _handle_unexpected)
