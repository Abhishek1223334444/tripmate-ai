"""Database engine and session management.

Provides a lazily-created SQLAlchemy engine/sessionmaker and a FastAPI
dependency (:func:`get_db`) that yields a scoped session per request. Using a
factory keeps the engine out of import-time side effects, which matters for
tests that point at a throwaway SQLite database.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, settings as default_settings
from app.database.models import Base
from app.utils.logging import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def init_engine(settings: Settings | None = None) -> Engine:
    """Create (once) and return the SQLAlchemy engine."""
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine
    cfg = settings or default_settings
    kwargs: dict = {"echo": cfg.db_echo, "future": True, "pool_pre_ping": True}
    if cfg.database_url.startswith("sqlite"):
        # SQLite needs this to be usable across FastAPI's threadpool.
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = cfg.db_pool_size
        kwargs["max_overflow"] = cfg.db_max_overflow
    _engine = create_engine(cfg.database_url, **kwargs)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False, future=True)
    logger.info("db_engine_ready", extra={"dialect": _engine.dialect.name})
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    """Return the session factory, initialising the engine if needed."""
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def create_all() -> None:
    """Create tables directly (used in tests / first-run without Alembic)."""
    engine = init_engine()
    Base.metadata.create_all(engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a transactional session."""
    session = get_sessionmaker()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def ping() -> bool:
    """Return ``True`` if the database is reachable."""
    from sqlalchemy import text

    try:
        engine = init_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("db_ping_failed", extra={"detail": str(exc)})
        return False


__all__ = ["init_engine", "get_sessionmaker", "create_all", "get_db", "ping"]
