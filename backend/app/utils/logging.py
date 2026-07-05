"""Structured logging utilities.

Emits single-line JSON log records so they can be shipped to log aggregators
(Datadog, Loki, CloudWatch) without a parsing step. Provides:

* :func:`configure_logging` — install the JSON formatter on the root logger.
* :func:`get_logger` — module-level logger accessor.
* :func:`log_context` — attach structured key/value pairs to a record.
* :func:`timed` — decorator that logs execution time of (async) callables.
"""

from __future__ import annotations

import functools
import json
import logging
import sys
import time
from typing import Any, Awaitable, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])

_RESERVED = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__)


class JsonFormatter(logging.Formatter):
    """Format log records as compact JSON lines."""

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        # Merge any structured extras passed via ``logger.info(..., extra={...})``.
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configure the root logger with a JSON stream handler (idempotent)."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    # Avoid duplicate handlers when called more than once (e.g. reload/tests).
    for handler in list(root.handlers):
        root.removeHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    # Quieten noisy third-party loggers.
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel("WARNING")


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger."""
    return logging.getLogger(name)


def log_context(logger: logging.Logger, event: str, /, **fields: Any) -> None:
    """Emit an ``INFO`` structured event with arbitrary key/value fields."""
    logger.info(event, extra=fields)


def timed(logger: logging.Logger | None = None, *, event: str | None = None) -> Callable[[F], F]:
    """Decorator logging the wall-clock duration of sync or async callables.

    Args:
        logger: Logger to write to; defaults to a logger named after the module.
        event: Optional event label; defaults to the wrapped function name.
    """

    def decorator(func: F) -> F:
        log = logger or get_logger(func.__module__)
        label = event or func.__qualname__

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed = (time.perf_counter() - start) * 1000
                log.info(label, extra={"duration_ms": round(elapsed, 2)})

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            try:
                return await func(*args, **kwargs)  # type: ignore[misc]
            finally:
                elapsed = (time.perf_counter() - start) * 1000
                log.info(label, extra={"duration_ms": round(elapsed, 2)})

        wrapper = async_wrapper if _is_async(func) else sync_wrapper
        return wrapper  # type: ignore[return-value]

    return decorator


def _is_async(func: Callable[..., Any]) -> bool:
    import inspect

    return inspect.iscoroutinefunction(func)


__all__ = [
    "configure_logging",
    "get_logger",
    "log_context",
    "timed",
    "Awaitable",
]
