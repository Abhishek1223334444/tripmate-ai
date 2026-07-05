"""AviationStack flight-data service.

Fetches route/airline metadata from the AviationStack REST API. AviationStack
returns operational flight data (airlines, flight numbers, schedules) but **not**
prices, so the flight agent's LLM step estimates fares from this raw data.

All network access is async (``httpx``) with a timeout and graceful degradation:
if the key is missing or the call fails, an empty list is returned and the caller
proceeds with LLM-estimated options instead of crashing.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings, settings as default_settings
from app.utils.errors import RateLimitError, UpstreamAPIError
from app.utils.logging import get_logger

logger = get_logger(__name__)


class AviationStackService:
    """Client for the AviationStack flights API."""

    def __init__(self, settings: Settings | None = None, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings or default_settings
        self._client = client  # injectable for tests

    @property
    def available(self) -> bool:
        """Whether an AviationStack key is configured."""
        return self._settings.has_flight_api

    async def search_flights(
        self,
        origin: str | None = None,
        destination: str | None = None,
        *,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Return raw flight records for a route.

        Args:
            origin: IATA code or city name for the departure airport.
            destination: IATA code or city name for the arrival airport.
            limit: Maximum number of records to request.

        Returns:
            A list of normalised flight dictionaries (possibly empty).
        """
        if not self.available:
            logger.warning("aviationstack_unconfigured")
            return []

        params: dict[str, Any] = {"access_key": self._settings.aviationstack_api_key, "limit": limit}
        if origin and len(origin) == 3:
            params["dep_iata"] = origin.upper()
        if destination and len(destination) == 3:
            params["arr_iata"] = destination.upper()

        url = f"{self._settings.aviationstack_base_url}/flights"
        try:
            data = await self._get(url, params)
        except RateLimitError:
            raise
        except UpstreamAPIError as exc:
            logger.error("aviationstack_failed", extra={"detail": exc.message})
            return []

        records = data.get("data", []) if isinstance(data, dict) else []
        flights = [self._normalise(rec) for rec in records[:limit]]
        logger.info("aviationstack_results", extra={"count": len(flights), "route": f"{origin}->{destination}"})
        return flights

    async def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        """Perform the GET request, translating transport errors."""
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.http_timeout_seconds)
        try:
            resp = await client.get(url, params=params)
            if resp.status_code == 429:
                raise RateLimitError("AviationStack rate limit reached.")
            resp.raise_for_status()
            payload = resp.json()
        except httpx.HTTPStatusError as exc:
            raise UpstreamAPIError(f"AviationStack HTTP {exc.response.status_code}.") from exc
        except httpx.HTTPError as exc:
            raise UpstreamAPIError(f"AviationStack network error: {exc}") from exc
        finally:
            if owns_client:
                await client.aclose()

        # AviationStack signals auth/quota problems inside a 200 body.
        if isinstance(payload, dict) and "error" in payload:
            info = payload["error"]
            code = info.get("code") if isinstance(info, dict) else str(info)
            if code in {"rate_limit_reached", "usage_limit_reached"}:
                raise RateLimitError("AviationStack usage/rate limit reached.")
            raise UpstreamAPIError(f"AviationStack error: {code}")
        return payload

    @staticmethod
    def _normalise(rec: dict[str, Any]) -> dict[str, Any]:
        """Flatten an AviationStack record into the fields the agent needs."""
        airline = (rec.get("airline") or {})
        flight = (rec.get("flight") or {})
        dep = (rec.get("departure") or {})
        arr = (rec.get("arrival") or {})
        return {
            "airline": airline.get("name"),
            "flight_number": flight.get("iata") or flight.get("number"),
            "departure_airport": dep.get("airport"),
            "departure_iata": dep.get("iata"),
            "departure_time": dep.get("scheduled"),
            "arrival_airport": arr.get("airport"),
            "arrival_iata": arr.get("iata"),
            "arrival_time": arr.get("scheduled"),
            "flight_status": rec.get("flight_status"),
        }


__all__ = ["AviationStackService"]
