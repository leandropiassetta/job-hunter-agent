"""Matching persistence and local CLI tests against real PostgreSQL."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from typer.testing import CliRunner

from job_hunter.application.catalog import CatalogService, ManualJobImportResult
from job_hunter.application.matching import (
    EvaluateOpportunityCommand,
    EvaluateOpportunityResult,
    MatchingService,
)
from job_hunter.application.profile import ImportProfileResult, ProfileService
from job_hunter.cli import app
from job_hunter.config.models import BusinessRules
from job_hunter.infrastructure.database.catalog_uow import (
    SqlAlchemyCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.matching_uow import (
    SqlAlchemyMatchingUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.profile_uow import (
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import

pytestmark = pytest.mark.postgresql


def _import_inputs(
    engine: Engine,
    recorded_at: datetime,
) -> tuple[ImportProfileResult, ManualJobImportResult]:
    profile = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine)).import_profile(
        build_local_profile_import(
            Path("config/profile_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=recorded_at,
        )
    )
    job = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)).import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=recorded_at,
        )
    )
    return profile, job


def _command(
    profile: ImportProfileResult,
    job: ManualJobImportResult,
    rules: BusinessRules,
    evaluated_at: datetime,
) -> EvaluateOpportunityCommand:
    return EvaluateOpportunityCommand(
        evaluation_request_id=uuid4(),
        user_id=profile.user.user_id,
        opportunity_id=job.opportunity.opportunity_id,
        opportunity_scope=job.opportunity.scope,
        evaluated_at=evaluated_at,
        rules=rules,
    )


def test_matching_survives_restart_and_preserves_exact_evidence(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    profile, job = _import_inputs(postgresql_engine, reference_time)
    factory = SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)
    command = _command(profile, job, rules, reference_time)

    created = MatchingService(factory).evaluate_opportunity(command)
    with SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        stored_match = unit_of_work.matches.get_match(
            command.user_id,
            command.opportunity_id,
        )
        stored_evaluation = unit_of_work.matches.get_evaluation(
            command.user_id,
            created.evaluation.evaluation_id,
        )
        stored_policy = unit_of_work.policies.get(
            created.evaluation.matching_input.scoring_policy_version_id
        )

    assert stored_match == created.match
    assert stored_evaluation == created.evaluation
    assert stored_policy is not None
    assert stored_policy.rules_sha256
    assert created.evaluation.matching_input.resume_version_id == (
        profile.resume_version.resume_version_id
    )
    assert created.evaluation.matching_input.preference_version_id == (
        profile.preference_version.preference_version_id
    )
    assert created.evaluation.matching_input.evidence[0].source_posting_observation_id == (
        job.observation.observation_id
    )


def test_request_retry_is_idempotent_and_new_request_appends(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    profile, job = _import_inputs(postgresql_engine, reference_time)
    service = MatchingService(SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine))
    command = _command(profile, job, rules, reference_time)

    first = service.evaluate_opportunity(command)
    repeated = service.evaluate_opportunity(
        command.model_copy(update={"evaluated_at": reference_time + timedelta(minutes=1)})
    )
    second = service.evaluate_opportunity(
        command.model_copy(
            update={
                "evaluation_request_id": uuid4(),
                "evaluated_at": reference_time + timedelta(minutes=1),
            }
        )
    )

    assert first.created
    assert not repeated.created
    assert repeated.evaluation == first.evaluation
    assert second.created
    assert second.match.current_evaluation_id == second.evaluation.evaluation_id
    with SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        evaluations = unit_of_work.matches.list_evaluations(
            command.user_id,
            first.match.match_id,
        )
    assert evaluations == [first.evaluation, second.evaluation]


def test_concurrent_retry_creates_one_evaluation(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    profile, job = _import_inputs(postgresql_engine, reference_time)
    service = MatchingService(SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine))
    command = _command(profile, job, rules, reference_time)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(service.evaluate_opportunity, command) for _ in range(2)]
        results: list[EvaluateOpportunityResult] = [future.result(timeout=5) for future in futures]

    assert sum(result.created for result in results) == 1
    assert len({result.evaluation.evaluation_id for result in results}) == 1


def test_database_rejects_evidence_outside_opportunity(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    profile, job = _import_inputs(postgresql_engine, reference_time)
    evaluation = (
        MatchingService(SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine))
        .evaluate_opportunity(_command(profile, job, rules, reference_time))
        .evaluation
    )

    with (
        pytest.raises(IntegrityError) as failure,
        postgresql_engine.begin() as connection,
    ):
        connection.execute(
            text(
                """
                    INSERT INTO matching_evaluation_evidence (
                        evaluation_id,
                        source_posting_id,
                        source_posting_observation_id,
                        opportunity_id,
                        opportunity_scope_key,
                        payload_sha256
                    ) VALUES (
                        :evaluation_id,
                        :source_posting_id,
                        :observation_id,
                        :opportunity_id,
                        :scope_key,
                        :payload_sha256
                    )
                """
            ),
            {
                "evaluation_id": evaluation.evaluation_id,
                "source_posting_id": uuid4(),
                "observation_id": uuid4(),
                "opportunity_id": evaluation.opportunity_id,
                "scope_key": evaluation.opportunity_scope.key,
                "payload_sha256": "a" * 64,
            },
        )
    diagnostic = getattr(failure.value.orig, "diag", None)
    constraint = getattr(diagnostic, "constraint_name", None)
    assert constraint is not None
    assert constraint.startswith("fk_matching_evidence_")


def test_local_match_cli_runs_the_persisted_flow(
    postgresql_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    database_url = os.environ["JOB_HUNTER_TEST_DATABASE_URL"]
    monkeypatch.setenv("JOB_HUNTER_DATABASE_URL", database_url)
    output = tmp_path / "matching.md"

    result = CliRunner().invoke(
        app,
        [
            "local-match",
            "--profile",
            "config/profile_import.example.toml",
            "--job",
            "config/manual_job_import.example.toml",
            "--allowed-root",
            "config",
            "--markdown",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "Evaluation ID:" in result.output
    assert "Score:" in result.output
    assert "Hash da entrada" in output.read_text(encoding="utf-8")
