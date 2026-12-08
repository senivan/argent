import logging

from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase

from argent.config import Settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def database_url(settings: Settings) -> URL:
    return URL.create(
        "postgresql+psycopg",
        username=settings.db_user,
        password=settings.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        database_url(settings),
        connect_args={"connect_timeout": 2},
        pool_pre_ping=True,
        pool_timeout=2,
    )


def postgres_is_ready(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SET LOCAL statement_timeout = '2s'"))
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.warning("PostgreSQL readiness probe failed (%s)", type(exc).__name__)
        return False
    return True
