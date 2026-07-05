"""Shared pytest fixtures.

Configures the app for fully offline testing: a throwaway SQLite database and
no external API keys, so every agent exercises its deterministic fallback path
(no network, no Groq/Tavily/AviationStack calls). Environment variables are set
*before* any application module is imported so the cached settings singleton
picks them up.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

# --- configure environment BEFORE importing app modules ------------------
_TMP_DB = Path(tempfile.gettempdir()) / "tripmate_test.db"
os.environ.update(
    {
        "ENVIRONMENT": "development",
        "DATABASE_URL": f"sqlite:///{_TMP_DB}",
        "GROQ_API_KEY": "",
        "AVIATIONSTACK_API_KEY": "",
        "TAVILY_API_KEY": "",
        "OPENWEATHER_API_KEY": "",
        "LOG_LEVEL": "WARNING",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session")
def settings():
    """Session-wide settings (no API keys → fallback mode)."""
    return get_settings()


@pytest.fixture()
def container(settings):
    """A fresh DI container wired with fallback-mode services."""
    from app.container import Container

    return Container(settings)


@pytest.fixture()
def fresh_db():
    """Recreate the SQLite schema before each test that needs the DB."""
    from app.database.models import Base
    from app.database.session import init_engine

    engine = init_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(fresh_db):
    """FastAPI test client with startup/shutdown lifespan executed."""
    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def sample_trip():
    """A representative parsed trip for agent tests."""
    from datetime import date

    from app.schemas.trip import TripInfo

    return TripInfo(
        origin="Delhi",
        destination="Tokyo",
        start_date=date(2026, 10, 1),
        duration_days=5,
        passengers=2,
        budget=2500,
        currency="USD",
        trip_type="honeymoon",
        interests=["food", "culture"],
    )
