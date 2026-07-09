"""Application configuration.

Centralised, type-safe settings loaded from environment variables (and an
optional ``.env`` file) using Pydantic v2 ``BaseSettings``. Import the module
level :data:`settings` singleton everywhere instead of reading ``os.environ``
directly so configuration stays in one place and is easy to test.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings.

    Values are read from the process environment first and fall back to a
    ``.env`` file at the backend root. Unknown environment variables are
    ignored so the same file can be shared with other tooling.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application -----------------------------------------------------
    app_name: str = "TripMate AI"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_prefix: str = "/api"
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])
    default_origin: str = Field(
        default="",
        description="Fallback departure city used when the user does not specify one.",
    )

    # --- LLM (Groq) ------------------------------------------------------
    groq_api_key: str = Field(default="", description="Groq API key.")
    groq_model: str = "llama-3.3-70b-versatile"
    llm_temperature: float = 0.4
    llm_max_tokens: int = 4096
    llm_timeout_seconds: int = 60
    llm_max_retries: int = 2

    # --- Flight search (AviationStack) -----------------------------------
    aviationstack_api_key: str = Field(default="", description="AviationStack key.")
    aviationstack_base_url: str = "https://api.aviationstack.com/v1"

    # --- Hotel / web search (Tavily) -------------------------------------
    tavily_api_key: str = Field(default="", description="Tavily API key.")
    tavily_max_results: int = 8

    # --- Optional bonus integrations -------------------------------------
    openweather_api_key: str = Field(default="", description="OpenWeather key.")
    exchangerate_api_key: str = Field(default="", description="Currency key.")
    google_maps_api_key: str = Field(default="", description="Google Maps key.")

    # --- Database --------------------------------------------------------
    database_url: str = Field(
        default="postgresql+psycopg://tripmate:tripmate@localhost:5432/tripmate",
        description="SQLAlchemy connection URL (use psycopg v3 driver).",
    )
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # --- HTTP client -----------------------------------------------------
    http_timeout_seconds: float = 20.0

    @property
    def has_llm(self) -> bool:
        """Whether a Groq key is configured."""
        return bool(self.groq_api_key)

    @property
    def has_flight_api(self) -> bool:
        """Whether AviationStack is configured."""
        return bool(self.aviationstack_api_key)

    @property
    def has_hotel_api(self) -> bool:
        """Whether Tavily is configured."""
        return bool(self.tavily_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance (dependency-injection friendly)."""
    return Settings()


settings = get_settings()
