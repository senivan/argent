from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI

from argent.api.health import health_router
from argent.config import Settings
from argent.integrations.postgres import create_database_engine, postgres_is_ready
from argent.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    engine = create_database_engine(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Argent", lifespan=lifespan)
    app.state.database_engine = engine
    app.include_router(health_router(partial(postgres_is_ready, engine)))
    return app
