"""Tests for portable SQLAlchemy engine configuration."""

from job_hunter.infrastructure.database.engine import create_database_engine


def test_provider_neutral_postgresql_url_uses_psycopg_3() -> None:
    engine = create_database_engine(
        "postgresql://job_hunter:not-a-real-secret@database.internal:5432/job_hunter"
    )

    try:
        assert engine.url.drivername == "postgresql+psycopg"
        assert engine.url.host == "database.internal"
        assert engine.url.database == "job_hunter"
    finally:
        engine.dispose()


def test_explicit_database_driver_is_preserved() -> None:
    engine = create_database_engine("sqlite+pysqlite:///:memory:")

    try:
        assert engine.url.drivername == "sqlite+pysqlite"
    finally:
        engine.dispose()
