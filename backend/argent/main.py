from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI

from argent.api.batches import router as batches_router
from argent.api.catalogue import router as catalogue_router
from argent.api.chemistry import router as chemistry_router
from argent.api.film import router as film_router
from argent.api.health import health_router
from argent.api.media import router as media_router
from argent.api.operations import inventory, procurement
from argent.api.recipes import router as recipes_router
from argent.api.solutions import router as solutions_router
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
    app.state.settings = settings
    app.state.barcode_upcitemdb_enabled = settings.barcode_upcitemdb_enabled
    app.include_router(health_router(partial(postgres_is_ready, engine)))
    app.include_router(catalogue_router)
    app.include_router(procurement)
    app.include_router(inventory)
    app.include_router(film_router)
    app.include_router(chemistry_router)
    app.include_router(solutions_router)
    app.include_router(recipes_router)
    app.include_router(batches_router)
    app.include_router(media_router)
    return app
