"""Weather service (bonus feature).

Provides destination weather advice via the OpenWeather API when configured. If
no key is present it returns ``None`` and the response agent still generates
sensible seasonal advice from the LLM.
"""

from __future__ import annotations

from typing import Optional

import httpx

from app.config import Settings, settings as default_settings
from app.schemas.trip import WeatherAdvice
from app.utils.logging import get_logger

logger = get_logger(__name__)

GEO_URL = "https://api.openweathermap.org/geo/1.0/direct"
FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"


class WeatherService:
    """Client for OpenWeather (optional)."""

    def __init__(self, settings: Settings | None = None, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings or default_settings
        self._client = client

    @property
    def available(self) -> bool:
        """Whether an OpenWeather key is configured."""
        return bool(self._settings.openweather_api_key)

    async def get_advice(self, destination: str) -> Optional[WeatherAdvice]:
        """Return a :class:`WeatherAdvice` for ``destination`` or ``None``."""
        if not self.available or not destination:
            return None
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.http_timeout_seconds)
        try:
            geo = await client.get(
                GEO_URL, params={"q": destination, "limit": 1, "appid": self._settings.openweather_api_key}
            )
            geo.raise_for_status()
            places = geo.json()
            if not places:
                return None
            lat, lon = places[0]["lat"], places[0]["lon"]
            fc = await client.get(
                FORECAST_URL,
                params={"lat": lat, "lon": lon, "units": "metric", "appid": self._settings.openweather_api_key},
            )
            fc.raise_for_status()
            return self._summarise(fc.json())
        except httpx.HTTPError as exc:
            logger.error("weather_error", extra={"detail": str(exc)})
            return None
        finally:
            if owns_client:
                await client.aclose()

    @staticmethod
    def _summarise(payload: dict) -> WeatherAdvice:
        """Summarise a 5-day/3-hour forecast into simple advice."""
        entries = payload.get("list", [])
        temps = [e["main"]["temp"] for e in entries if "main" in e]
        conditions = [e["weather"][0]["main"] for e in entries if e.get("weather")]
        high = round(max(temps), 1) if temps else None
        low = round(min(temps), 1) if temps else None
        common = max(set(conditions), key=conditions.count) if conditions else "variable"
        notes: list[str] = []
        if high and high >= 28:
            notes.append("Pack light, breathable clothing and sun protection.")
        if low is not None and low <= 10:
            notes.append("Bring warm layers for cooler mornings and evenings.")
        if "Rain" in conditions:
            notes.append("Carry a compact umbrella or rain jacket.")
        return WeatherAdvice(
            summary=f"Expect mostly {common.lower()} conditions.",
            average_high_c=high,
            average_low_c=low,
            packing_notes=notes,
        )


__all__ = ["WeatherService"]
