"""Operational health endpoint tests."""

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

from job_hunter.api import create_app
from job_hunter.api.settings import ApiSettings


def _settings() -> ApiSettings:
    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://fictitious.invalid/job_hunter"),
        local_user_id=uuid4(),
        local_api_token=SecretStr("fictitious-local-token-value"),
        rules_path=Path("config/business_rules.example.toml"),
    )


def test_liveness_does_not_depend_on_database_but_readiness_does(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")

    def unavailable_connection() -> None:
        raise OperationalError("SELECT 1", {}, RuntimeError("database unavailable"))

    monkeypatch.setattr(engine, "connect", unavailable_connection)
    with TestClient(create_app(_settings(), engine=engine)) as client:
        health = client.get("/api/health")
        readiness = client.get("/api/ready")

    assert health.status_code == 200
    assert readiness.status_code == 503
    assert readiness.json() == {"detail": "database is unavailable"}
