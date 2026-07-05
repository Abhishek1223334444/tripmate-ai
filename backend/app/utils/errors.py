"""Typed exception hierarchy and FastAPI exception handlers.

Every failure the system can anticipate (bad user input, upstream API outage,
LLM failure, rate limiting) maps to a :class:`TripMateError` subclass carrying a
stable ``code`` and an HTTP ``status_code``. This keeps error handling explicit
and gives the frontend machine-readable error codes instead of stack traces.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from app.utils.logging import get_logger

logger = get_logger(__name__)


class TripMateError(Exception):
    """Base class for all application errors.

    Attributes:
        message: Human-readable description.
        code: Stable machine-readable error code.
        status_code: HTTP status to return at the API boundary.
        details: Optional structured context (never contains secrets).
    """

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
        """Serialise to the API error envelope."""
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class InvalidRequestError(TripMateError):
    """The user request could not be understood or is missing required info."""

    code = "invalid_request"
    status_code = 422


class MissingDatesError(InvalidRequestError):
    """Travel dates could not be determined from the request."""

    code = "missing_dates"


class UpstreamAPIError(TripMateError):
    """A third-party API (flights/hotels/weather) failed."""

    code = "upstream_api_error"
    status_code = 502


class RateLimitError(TripMateError):
    """A third-party API or the LLM returned a rate-limit response."""

    code = "rate_limited"
    status_code = 429


class LLMError(TripMateError):
    """The language model failed to produce a usable response."""

    code = "llm_error"
    status_code = 502


class NotFoundError(TripMateError):
    """A requested resource (e.g. conversation) does not exist."""

    code = "not_found"
    status_code = 404


async def tripmate_error_handler(request: Request, exc: TripMateError) -> JSONResponse:
    """Return a structured JSON envelope for known application errors."""
    logger.warning(
        "handled_error",
        extra={"code": exc.code, "path": request.url.path, "detail": exc.message},
    )
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unexpected errors; logs the traceback, hides internals."""
    logger.error("unhandled_error", exc_info=exc, extra={"path": request.url.path})
    body = {"error": {"code": "internal_error", "message": "An unexpected error occurred.", "details": {}}}
    return JSONResponse(status_code=500, content=body)


def register_exception_handlers(app: Any) -> None:
    """Attach the handlers above to a FastAPI application."""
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
