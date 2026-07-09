from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from app.utils.logging import get_logger

logger = get_logger(__name__)


class TripMateError(Exception):

    code: str = "tripmate_error"
    status_code: int = 500

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class InvalidRequestError(TripMateError):

    code = "invalid_request"
    status_code = 422


class MissingDatesError(InvalidRequestError):

    code = "missing_dates"


class UpstreamAPIError(TripMateError):

    code = "upstream_api_error"
    status_code = 502


class RateLimitError(TripMateError):

    code = "rate_limited"
    status_code = 429


class LLMError(TripMateError):

    code = "llm_error"
    status_code = 502


class NotFoundError(TripMateError):

    code = "not_found"
    status_code = 404


async def tripmate_error_handler(request: Request, exc: TripMateError) -> JSONResponse:
    logger.warning(
        "handled_error",
        extra={"code": exc.code, "path": request.url.path, "detail": exc.message},
    )
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled_error", exc_info=exc, extra={"path": request.url.path})
    body = {"error": {"code": "internal_error", "message": "An unexpected error occurred.", "details": {}}}
    return JSONResponse(status_code=500, content=body)


def register_exception_handlers(app: Any) -> None:
    app.add_exception_handler(TripMateError, tripmate_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)


__all__ = [
    "TripMateError",
    "InvalidRequestError",
    "MissingDatesError",
    "UpstreamAPIError",
    "RateLimitError",
    "LLMError",
    "NotFoundError",
    "register_exception_handlers",
]
