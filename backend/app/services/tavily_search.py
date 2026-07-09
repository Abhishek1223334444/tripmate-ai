from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings, settings as default_settings
from app.utils.errors import RateLimitError, UpstreamAPIError
from app.utils.logging import get_logger

logger = get_logger(__name__)

TAVILY_URL = "https://api.tavily.com/search"


class TavilySearchService:

    def __init__(self, settings: Settings | None = None, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings or default_settings
        self._client = client

    @property
    def available(self) -> bool:
        return self._settings.has_hotel_api

    async def search(self, query: str, *, max_results: int | None = None) -> list[dict[str, Any]]:
        if not self.available:
            logger.warning("tavily_unconfigured", extra={"query": query})
            return []

        body = {
            "api_key": self._settings.tavily_api_key,
            "query": query,
            "max_results": max_results or self._settings.tavily_max_results,
            "search_depth": "advanced",
            "include_answer": False,
        }
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.http_timeout_seconds)
        try:
            resp = await client.post(TAVILY_URL, json=body)
            if resp.status_code == 429:
                raise RateLimitError("Tavily rate limit reached.")
            resp.raise_for_status()
            payload = resp.json()
        except httpx.HTTPStatusError as exc:
            logger.error("tavily_http_error", extra={"status": exc.response.status_code})
            return []
        except httpx.HTTPError as exc:
            logger.error("tavily_network_error", extra={"detail": str(exc)})
            return []
        finally:
            if owns_client:
                await client.aclose()

        results = payload.get("results", []) if isinstance(payload, dict) else []
        normalised = [
            {
                "title": r.get("title"),
                "url": r.get("url"),
                "content": r.get("content"),
                "score": r.get("score"),
            }
            for r in results
        ]
        logger.info("tavily_results", extra={"query": query, "count": len(normalised)})
        return normalised

    async def search_hotels(self, destination: str, budget_hint: str = "") -> list[dict[str, Any]]:
        angles = ["best hotels", "budget hotels", "luxury hotels", "family friendly hotels"]
        seen: set[str] = set()
        merged: list[dict[str, Any]] = []
        for angle in angles:
            query = f"{angle} in {destination} {budget_hint}".strip()
            for item in await self.search(query, max_results=4):
                key = item.get("url") or item.get("title") or ""
                if key and key in seen:
                    continue
                if key:
                    seen.add(key)
                item["angle"] = angle
                merged.append(item)
        return merged


__all__ = ["TavilySearchService"]
