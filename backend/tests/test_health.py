from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError

from argent.config import Settings
from argent.main import create_app


def test_liveness_does_not_query_the_database() -> None:
    with (
        patch("argent.main.postgres_is_ready") as probe,
        TestClient(create_app(Settings(db_password=SecretStr("test")))) as client,
    ):
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    probe.assert_not_called()


def test_readiness_executes_a_database_query() -> None:
    with (
        patch("argent.main.create_database_engine") as create_engine,
        TestClient(create_app(Settings(db_password=SecretStr("test")))) as client,
    ):
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "up"}
    engine = create_engine.return_value
    connection = engine.connect.return_value.__enter__.return_value
    assert str(connection.execute.call_args.args[0]) == "SELECT 1"
    engine.dispose.assert_called_once()


def test_readiness_returns_503_when_postgres_is_unavailable() -> None:
    with (
        patch("argent.main.create_database_engine") as create_engine,
        TestClient(create_app(Settings(db_password=SecretStr("test")))) as client,
    ):
        create_engine.return_value.connect.side_effect = OperationalError(
            None, None, Exception("private database diagnostic")
        )
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "down"}
