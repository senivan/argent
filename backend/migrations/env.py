# ruff: noqa: F401
from alembic import context
from sqlalchemy import create_engine, pool

from argent.config import Settings
from argent.integrations import (
    batches,
    catalogue,
    chemistry,
    film,
    inventory,
    media,
    recipes,
    solutions,
)
from argent.integrations.postgres import Base, database_url
from argent.logging import configure_logging

settings = context.config.attributes.get("settings") or Settings()
configure_logging(settings.log_level)
url = database_url(settings)


def run_online(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    supplied_connection = context.config.attributes.get("connection")
    if supplied_connection is not None:
        run_online(supplied_connection)
    else:
        engine = create_engine(url, connect_args={"connect_timeout": 2}, poolclass=pool.NullPool)
        with engine.connect() as connection:
            run_online(connection)
