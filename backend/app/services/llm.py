"""Groq LLM service.

Thin, well-typed wrapper around ``langchain-groq``'s :class:`ChatGroq` that:

* lazily builds and caches the chat model,
* exposes ``acomplete`` (free-form text) and ``astructured`` (Pydantic output),
* logs latency and token usage,
* degrades gracefully: when no API key is configured or a call fails, it returns
  a caller-supplied fallback instead of crashing the whole graph.

The service is instantiated once and injected into agents (no globals).
"""

from __future__ import annotations

import asyncio
import time
from typing import Callable, Optional, Sequence, TypeVar

from pydantic import BaseModel

from app.config import Settings, settings as default_settings
from app.utils.errors import LLMError, RateLimitError
from app.utils.logging import get_logger

logger = get_logger(__name__)

Messages = Sequence[tuple[str, str]]
TModel = TypeVar("TModel", bound=BaseModel)


class LLMService:
    """Async facade over the Groq chat model."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or default_settings
        self._model = None  # lazily constructed ChatGroq instance

    @property
    def available(self) -> bool:
        """Whether a Groq API key is configured."""
        return self._settings.has_llm

    def _get_model(self):
        """Build (once) and return the underlying ChatGroq model."""
        if self._model is not None:
            return self._model
        if not self.available:
            raise LLMError("Groq API key is not configured.")
        try:
            from langchain_groq import ChatGroq
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise LLMError("langchain-groq is not installed.") from exc

        self._model = ChatGroq(
            model=self._settings.groq_model,
            temperature=self._settings.llm_temperature,
            max_tokens=self._settings.llm_max_tokens,
            timeout=self._settings.llm_timeout_seconds,
            max_retries=self._settings.llm_max_retries,
            api_key=self._settings.groq_api_key,
        )
        return self._model

    async def acomplete(self, messages: Messages, *, fallback: Optional[str] = None) -> str:
        """Return free-form text for ``messages``.

        On any failure (or when unconfigured) returns ``fallback`` if provided,
        otherwise raises :class:`LLMError`.
        """
        if not self.available:
            if fallback is not None:
                logger.warning("llm_unconfigured_fallback", extra={"mode": "text"})
                return fallback
            raise LLMError("LLM not configured and no fallback supplied.")

        model = self._get_model()
        attempts = max(1, self._settings.llm_max_retries + 1)
        start = time.perf_counter()
        for attempt in range(1, attempts + 1):
            try:
                result = await model.ainvoke(list(messages))
            except Exception as exc:  # noqa: BLE001 - normalise provider errors
                if attempt < attempts:
                    logger.warning(
                        "llm_text_retry",
                        extra={"attempt": attempt, "max": attempts, "detail": str(exc)[:200]},
                    )
                    await asyncio.sleep(self._backoff_seconds(attempt, exc))
                    continue
                self._handle_error(exc, "text")
                if fallback is not None:
                    logger.warning("llm_text_fallback")
                    return fallback
                if self._is_rate_limit(exc):
                    raise RateLimitError("Groq rate limit reached; please retry shortly.") from exc
                raise LLMError(f"LLM text call failed: {exc}") from exc
            self._log_usage(result, start, "text")
            return str(getattr(result, "content", result))
        raise LLMError("LLM text call failed: exhausted retries.")  # pragma: no cover

    async def astructured(
        self,
        messages: Messages,
        schema: type[TModel],
        *,
        fallback: Optional[Callable[[], TModel]] = None,
    ) -> TModel:
        """Return a validated ``schema`` instance produced by the model.

        Uses ChatGroq structured output. On failure (or when unconfigured) calls
        ``fallback`` if provided, otherwise raises :class:`LLMError`.
        """
        if not self.available:
            if fallback is not None:
                logger.warning("llm_unconfigured_fallback", extra={"mode": "structured", "schema": schema.__name__})
                return fallback()
            raise LLMError("LLM not configured and no fallback supplied.")

        model = self._get_model()
        structured = model.with_structured_output(schema)
        attempts = max(1, self._settings.llm_max_retries + 1)
        start = time.perf_counter()
        last_exc: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                result = await structured.ainvoke(list(messages))
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning(
                    "llm_structured_retry",
                    extra={"schema": schema.__name__, "attempt": attempt, "max": attempts, "detail": str(exc)[:200]},
                )
                if attempt < attempts:
                    # Exponential backoff to ride out transient/rate errors.
                    await asyncio.sleep(self._backoff_seconds(attempt, exc))
                    continue
                self._handle_error(exc, "structured")
                if fallback is not None:
                    logger.warning("llm_structured_fallback", extra={"schema": schema.__name__})
                    return fallback()
                if self._is_rate_limit(exc):
                    raise RateLimitError("Groq rate limit reached; please retry shortly.") from exc
                raise LLMError(f"LLM structured call failed: {exc}") from exc
            elapsed = (time.perf_counter() - start) * 1000
            logger.info(
                "llm_call",
                extra={"mode": "structured", "schema": schema.__name__, "attempt": attempt, "duration_ms": round(elapsed, 2)},
            )
            if not isinstance(result, schema):  # pragma: no cover - defensive
                result = schema.model_validate(result)
            return result
        # Unreachable, but keeps type-checkers satisfied.
        raise LLMError(f"LLM structured call failed: {last_exc}")

    # -- internals --------------------------------------------------------
    @staticmethod
    def _is_rate_limit(exc: Exception) -> bool:
        """Whether ``exc`` looks like a provider rate-limit (HTTP 429)."""
        message = str(exc).lower()
        return "rate limit" in message or "429" in message

    def _backoff_seconds(self, attempt: int, exc: Exception) -> float:
        """Delay before the next retry; longer for rate-limit errors."""
        base = 3.0 if self._is_rate_limit(exc) else 0.5
        return base * (2 ** (attempt - 1))

    def _handle_error(self, exc: Exception, mode: str) -> None:
        """Log an error and classify it (does not raise)."""
        logger.error(
            "llm_error",
            extra={"mode": mode, "rate_limited": self._is_rate_limit(exc), "detail": str(exc)[:300]},
        )

    def _log_usage(self, result: object, start: float, mode: str) -> None:
        """Emit latency and (best-effort) token usage."""
        elapsed = (time.perf_counter() - start) * 1000
        usage = getattr(result, "usage_metadata", None) or {}
        logger.info(
            "llm_call",
            extra={
                "mode": mode,
                "duration_ms": round(elapsed, 2),
                "input_tokens": usage.get("input_tokens"),
                "output_tokens": usage.get("output_tokens"),
                "total_tokens": usage.get("total_tokens"),
            },
        )


__all__ = ["LLMService", "Messages"]
