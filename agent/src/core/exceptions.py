"""Centralized FastAPI exception handlers returning structured JSON errors."""

import logging
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("devstation.errors")


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent HTTP, validation, and fallback exception handlers."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            error_payload = {
                "code": "http_error",
                "status": exc.status_code,
                "message": str(exc.detail.get("message") or "Request failed."),
                **{k: v for k, v in exc.detail.items() if k != "message"},
            }
        else:
            error_payload = {
                "code": "http_error",
                "message": str(exc.detail),
                "status": exc.status_code,
            }
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": error_payload},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": exc.errors(),
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled internal agent error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "An unexpected internal error occurred.",
                }
            },
        )
