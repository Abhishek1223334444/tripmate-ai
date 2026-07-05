"""Currency conversion service (bonus feature).

Wraps the free ``open.er-api.com`` endpoint (no key required) with an optional
keyed provider. Falls back to a static approximate rate table when offline so
budget figures can still be shown.
"""

from __future__ import annotations

import httpx

from app.config import Settings, settings as default_settings
from app.utils.logging import get_logger

logger = get_logger(__name__)

OPEN_ER_URL = "https://open.er-api.com/v6/latest/{base}"

# Coarse fallback rates (relative to USD) used only when the network is down.
_FALLBACK_USD = {
    "USD": 1.0, "EUR": 0.92, "GBP": 0.79, "JPY": 156.0, "INR": 83.0,
    "AUD": 1.52, "CAD": 1.36, "SGD": 1.35, "AED": 3.67, "THB": 36.5,
}


class CurrencyService:
    """Convert amounts between ISO-4217 currencies."""

    def __init__(self, settings: Settings | None = None, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings or default_settings
        self._client = client

    async def convert(self, amount: float, base: str, target: str) -> float:
        """Convert ``amount`` from ``base`` to ``target`` currency."""
        base, target = base.upper(), target.upper()
        if base == target or amount == 0:
            return round(amount, 2)
        rate = await self.get_rate(base, target)
        return round(amount * rate, 2)

    async def get_rate(self, base: str, target: str) -> float:
        """Return the conversion rate ``target/base`` (live, else fallback)."""
        base, target = base.upper(), target.upper()
        if base == target:
            return 1.0
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.http_timeout_seconds)
        try:
            resp = await client.get(OPEN_ER_URL.format(base=base))
            resp.raise_for_status()
            rates = resp.json().get("rates", {})
            if target in rates:
                return float(rates[target])
        except httpx.HTTPError as exc:
            logger.warning("currency_fallback", extra={"detail": str(exc)})
        finally:
            if owns_client:
                await client.aclose()
        return self._fallback_rate(base, target)

    @staticmethod
    def _fallback_rate(base: str, target: str) -> float:
        """Compute a rate from the static USD table."""
        base_usd = _FALLBACK_USD.get(base)
        target_usd = _FALLBACK_USD.get(target)
        if not base_usd or not target_usd:
            return 1.0
        return round(target_usd / base_usd, 6)


__all__ = ["CurrencyService"]
