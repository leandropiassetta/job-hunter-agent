"""Unknown interview indicator and its guarded migration (ADR-0026, decision 5)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from job_hunter.application.matching import ALGORITHM_VERSION, MatchingService
from job_hunter.config.models import BusinessRules
from job_hunter.infrastructure.database.matching_uow import SqlAlchemyMatchingUnitOfWorkFactory
from tests.integration.postgresql.test_matching_persistence import _command, _import_inputs

pytestmark = pytest.mark.postgresql

_PREVIOUS_REVISION = "20260922_0008"
_HISTORICAL_VALUE = 84.0


@pytest.fixture
def migrations(postgresql_engine: Engine) -> Iterator[Config]:
    config = Config(str(Path("alembic.ini")))
    config.set_main_option(
        "sqlalchemy.url", postgresql_engine.url.render_as_string(hide_password=False)
    )
    try:
        yield config
    finally:
        command.upgrade(config, "head")


def _evaluate(engine: Engine, rules: BusinessRules, reference_time: datetime) -> UUID:
    profile, job = _import_inputs(engine, reference_time)
    result = MatchingService(SqlAlchemyMatchingUnitOfWorkFactory(engine)).evaluate_opportunity(
        _command(profile, job, rules, reference_time)
    )
    return result.evaluation.evaluation_id


def _indicator(engine: Engine, evaluation_id: UUID) -> object:
    with engine.connect() as connection:
        return connection.execute(
            text(
                "SELECT interview_potential_heuristic FROM matching_evaluations "
                "WHERE evaluation_id = :evaluation_id"
            ),
            {"evaluation_id": evaluation_id},
        ).scalar_one()


def _nullable(engine: Engine) -> str:
    with engine.connect() as connection:
        return str(
            connection.execute(
                text(
                    "SELECT is_nullable FROM information_schema.columns "
                    "WHERE table_name = 'matching_evaluations' "
                    "AND column_name = 'interview_potential_heuristic'"
                )
            ).scalar_one()
        )


def _record_historical_value(engine: Engine, evaluation_id: UUID) -> None:
    # Stands for an evaluation written before ADR-0026 with the former copy.
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE matching_evaluations SET interview_potential_heuristic = :value "
                "WHERE evaluation_id = :evaluation_id"
            ),
            {"value": _HISTORICAL_VALUE, "evaluation_id": evaluation_id},
        )


def test_new_evaluation_stores_an_unknown_indicator(
    postgresql_engine: Engine, rules: BusinessRules, reference_time: datetime
) -> None:
    profile, job = _import_inputs(postgresql_engine, reference_time)
    created = MatchingService(
        SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)
    ).evaluate_opportunity(_command(profile, job, rules, reference_time))
    evaluation_id = created.evaluation.evaluation_id

    with SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        stored = unit_of_work.matches.get_evaluation(profile.user.user_id, evaluation_id)
    assert stored is not None
    assert stored.interview_potential_heuristic is None
    assert created.evaluation.matching_input.algorithm_version == ALGORITHM_VERSION
    assert _indicator(postgresql_engine, evaluation_id) is None
    assert _nullable(postgresql_engine) == "YES"


def test_historical_values_survive_downgrade_and_upgrade(
    postgresql_engine: Engine,
    rules: BusinessRules,
    reference_time: datetime,
    migrations: Config,
) -> None:
    evaluation_id = _evaluate(postgresql_engine, rules, reference_time)
    _record_historical_value(postgresql_engine, evaluation_id)

    command.downgrade(migrations, _PREVIOUS_REVISION)
    assert _nullable(postgresql_engine) == "NO"
    assert _indicator(postgresql_engine, evaluation_id) == _HISTORICAL_VALUE

    command.upgrade(migrations, "head")
    assert _nullable(postgresql_engine) == "YES"
    assert _indicator(postgresql_engine, evaluation_id) == _HISTORICAL_VALUE


def test_downgrade_refuses_unknown_indicators_without_changing_data(
    postgresql_engine: Engine,
    rules: BusinessRules,
    reference_time: datetime,
    migrations: Config,
) -> None:
    unknown_id = _evaluate(postgresql_engine, rules, reference_time)
    with postgresql_engine.connect() as connection:
        before = connection.execute(text("SELECT count(*) FROM matching_evaluations")).scalar_one()

    with pytest.raises(RuntimeError, match="interview_potential_heuristic"):
        command.downgrade(migrations, _PREVIOUS_REVISION)

    with postgresql_engine.connect() as connection:
        after = connection.execute(text("SELECT count(*) FROM matching_evaluations")).scalar_one()
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert after == before
    assert _indicator(postgresql_engine, unknown_id) is None
    assert _nullable(postgresql_engine) == "YES"
    assert version != _PREVIOUS_REVISION
