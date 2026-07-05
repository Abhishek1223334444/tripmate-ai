"""FastAPI application entry point.

Builds the app, wires shared singletons (DI container + compiled graph) into
``app.state`` during startup, registers routes and error handlers, enables CORS,
and (optionally) serves the static frontend so the whole thing runs from one
process during development.

Run with:  ``uvicorn app.main:app --reload``  (from the ``backend`` directory).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import settings
from app.container import Container
from app.database.session import create_all, init_engine
from app.graph.workflow import TravelPlannerGraph
from app.utils.errors import register_exception_handlers
from app.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)

# Repository root: .../tripmate-ai (parent of "backend").
_FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise shared resources on startup, dispose on shutdown."""
    configure_logging(settings.log_level)
    logger.info("startup", extra={"app": settings.app_name, "env": settings.environment})

    init_engine(settings)
    if settings.environment == "development":
        # Convenience for local dev; production should use Alembic migrations.
        create_all()

    container = Container(settings)
    app.state.container = container
    app.state.graph = TravelPlannerGraph(container)
    logger.info("ready", extra={"llm": settings.has_llm, "flights": settings.has_flight_api, "hotels": settings.has_hotel_api})
    yield
    logger.info("shutdown")


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(
        title=settings.app_name,
        description="Multi-agent AI travel planner powered by LangGraph + Groq.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    # Serve the static frontend at "/" when present.
    if _FRONTEND_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")

    return app


app = create_app()
