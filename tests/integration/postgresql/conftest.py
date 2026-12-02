"""PostgreSQL fixtures using the dedicated local test database."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from job_hunter.infrastructure.database.engine import create_database_engine

_TRUNCATE_ALL = (
    "TRUNCATE TABLE manual_applications, "
    "identity_oidc_authorization_attempts, "
    "user_opportunity_state_changes, user_opportunity_states, "
    "matching_reevaluation_attempts, matching_reevaluation_jobs, "
    "source_sync_attempts, source_sync_states, source_sync_jobs, "
    "public_source_batch_cache, source_sync_retained_batches, "
    "catalog_opportunity_postings, "
    "catalog_opportunities, catalog_source_posting_observations, "
    "catalog_source_postings, profile_preference_versions, "
    "profile_resume_versions, profile_users CASCADE"
)


_GUARDED_TABLES = (
    "matching_evaluations",
    "matching_reevaluation_jobs",
    "source_sync_retained_batches",
)


def _discard_test_evaluations(engine: Engine) -> None:
    """Empty rows that guarded downgrades refuse to discard (ADR-0026, ADR-0027).

    Those downgrades fail instead of changing data; the dedicated test database
    must not depend on rows left by a previous test or an interrupted run.
    """

    with engine.begin() as connection:
        for table in _GUARDED_TABLES:
            if connection.execute(text(f"SELECT to_regclass('{table}')")).scalar():
                connection.execute(text(f"TRUNCATE TABLE {table} CASCADE"))


def _alembic_config(database_url: str) -> Config:
    config = Config(str(Path("alembic.ini")))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


@pytest.fixture(scope="session")
def postgresql_engine() -> Iterator[Engine]:
    database_url = os.environ.get("JOB_HUNTER_TEST_DATABASE_URL")
    postgresql_required = os.environ.get("JOB_HUNTER_REQUIRE_POSTGRES_TESTS") == "1"
    if not database_url:
        if postgresql_required:
            pytest.fail("JOB_HUNTER_TEST_DATABASE_URL is required in this environment")
        pytest.skip("JOB_HUNTER_TEST_DATABASE_URL is not configured")

    engine = create_database_engine(database_url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        engine.dispose()
        if postgresql_required:
            pytest.fail(f"required PostgreSQL test database is unavailable: {error}")
        pytest.skip(f"PostgreSQL test database is unavailable: {error}")

    migration_config = _alembic_config(database_url)
    _discard_test_evaluations(engine)
    command.downgrade(migration_config, "base")
    command.upgrade(migration_config, "head")
    yield engine
    _discard_test_evaluations(engine)
    command.downgrade(migration_config, "base")
    engine.dispose()


@pytest.fixture(autouse=True)
def empty_profile_tables(postgresql_engine: Engine) -> Iterator[None]:
    with postgresql_engine.begin() as connection:
        connection.execute(text(_TRUNCATE_ALL))
    yield
