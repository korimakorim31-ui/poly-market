from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.health import router as health_router
from app.api.matches import router as matches_router
from app.config.settings import get_settings
from app.core.logging import configure_logging, get_logger
from app.database.session import dispose_engine, init_schema

logger = get_logger("app")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("startup", environment=settings.environment, version=__version__)
    if settings.database_url.startswith("sqlite"):
        await init_schema(settings)
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="Polymarket Football Bot",
        version=__version__,
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.include_router(health_router)
    application.include_router(matches_router)
    return application


app = create_app()
