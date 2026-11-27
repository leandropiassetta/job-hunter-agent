"""PostgreSQL tests for versioned matching invalidation and re-evaluation."""

import os
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from typing import override
from uuid import uuid4

import pytest
from sqlalchemy import Engine
from typer.testing import CliRunner

from job_hunter.application.catalog import CatalogService
from job_hunter.application.matching import EvaluateOpportunityCommand, MatchingService
from job_hunter.application.matching_invalidation import (
    InspectMatchDependenciesCommand,
    MatchingInvalidationService,
)
from job_hunter.application.matching_operations import (
    ClaimMatchReevaluationCommand,
    MatchReevaluationOperationsService,
    ScheduleMatchReevaluationCommand,
)
from job_hunter.application.matching_worker import (
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
    MatchingWorkerRunStatus,
)
from job_hunter.application.profile import (
    AddResumeVersionCommand,
    ProfileService,
    ResumeVersionWriteResult,
)
from job_hunter.cli import app
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, ScoreEvaluation
from job_hunter.domain.operations import OperationalJobStatus
from job_hunter.infrastructure.database import (
    SqlAlchemyCatalogUnitOfWorkFactory,
    SqlAlchemyMatchingUnitOfWorkFactory,
    SqlAlchemyOperationalUnitOfWorkFactory,
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.scoring.scorer import DeterministicScorer


class _BlockingScorer(DeterministicScorer):
    def __init__(self) -> None:
        self.started = Event()
        self.release = Event()

    @override
    def score(
        self,
        job: JobPosting,
        candidate: CandidateProfileVersion,
        rules: BusinessRules,
        *,
        evaluated_at: datetime | None = None,
    ) -> ScoreEvaluation:
        self.started.set()
        if not self.release.wait(timeout=5):
            raise TimeoutError("test scorer was not released")
        return super().score(
            job,
            candidate,
            rules,
            evaluated_at=evaluated_at,
        )


def _prepare_stale_match(
    engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> tuple[
    EvaluateOpportunityCommand,
    MatchingService,
    MatchingInvalidationService,
]:
    profile_service = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine))
    profile_command = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    profile_service.import_profile(profile_command)
    imported_job = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)).import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
    )
    matching_factory = SqlAlchemyMatchingUnitOfWorkFactory(engine)
    matching = MatchingService(matching_factory)
    command = EvaluateOpportunityCommand(
        evaluation_request_id=uuid4(),
        user_id=profile_command.user_id,
        opportunity_id=imported_job.opportunity.opportunity_id,
        opportunity_scope=imported_job.opportunity.scope,
        evaluated_at=reference_time,
        rules=rules,
    )
    matching.evaluate_opportunity(command)
    current_resume = profile_service.get_current_resume(command.user_id)
    profile_service.add_resume_version(
        AddResumeVersionCommand(
            user_id=command.user_id,
            recorded_at=reference_time + timedelta(minutes=1),
            actor="test-fixture",
            source=current_resume.source.model_copy(update={"content_sha256": "f" * 64}),
            content=current_resume.content.model_copy(
                update={"professional_summary": "Resumo ficticio revisado."}
            ),
        )
    )
    return command, matching, MatchingInvalidationService(matching_factory)


def _matching_operations_config() -> MatchingOperationsConfig:
    return MatchingOperationsConfig(
        scan_batch_size=100,
        max_attempts=3,
        base_backoff_seconds=10,
        max_backoff_seconds=60,
        jitter_seconds=0,
        lease_seconds=30,
    )


def test_postgresql_worker_persists_append_only_reevaluation(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, matching, invalidation = _prepare_stale_match(
        postgresql_engine,
        reference_time,
        rules,
    )
    operational_factory = SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine)
    operations = MatchReevaluationOperationsService(operational_factory)
    run_at = reference_time + timedelta(minutes=1)
    scheduled = MatchingReevaluationScheduler(
        invalidation,
        operations,
        _matching_operations_config(),
    ).schedule_user(
        user_id=command.user_id,
        rules=rules,
        inspected_at=run_at,
    )

    result = MatchingReevaluationWorker(
        invalidation,
        matching,
        operations,
        rules,
        clock=lambda: run_at,
    ).run_once(
        worker_id="matching-worker-postgresql",
        user_id=command.user_id,
    )

    assert scheduled.scheduled_count == 1
    assert result.status is MatchingWorkerRunStatus.EVALUATED
    assert result.job_id is not None
    with operational_factory() as unit_of_work:
        job = unit_of_work.match_jobs.get(result.job_id)
        attempts = unit_of_work.match_attempts.list_for_job(result.job_id)
    assert job is not None
    assert job.status is OperationalJobStatus.SUCCEEDED
    assert len(attempts) == 1
    assert attempts[0].evaluation_id == result.evaluation_id
    with SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        match = unit_of_work.matches.get_match(command.user_id, command.opportunity_id)
        assert match is not None
        evaluations = unit_of_work.matches.list_evaluations(command.user_id, match.match_id)
    assert len(evaluations) == 2


def test_postgresql_concurrency_preserves_one_active_job_and_claim(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, _, invalidation = _prepare_stale_match(
        postgresql_engine,
        reference_time,
        rules,
    )
    run_at = reference_time + timedelta(minutes=1)
    decision = invalidation.inspect(
        InspectMatchDependenciesCommand(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            opportunity_scope=command.opportunity_scope,
            inspected_at=run_at,
            rules=rules,
        )
    )
    config = _matching_operations_config()
    schedule_command = ScheduleMatchReevaluationCommand(
        match_id=decision.match.match_id,
        user_id=command.user_id,
        opportunity_id=command.opportunity_id,
        opportunity_scope=command.opportunity_scope,
        previous_evaluation_id=decision.previous_evaluation.evaluation_id,
        expected_dependency_sha256=decision.desired_snapshot.dependency_sha256,
        causes=decision.causes,
        scheduled_at=run_at,
        max_attempts=config.max_attempts,
        base_backoff_seconds=config.base_backoff_seconds,
        max_backoff_seconds=config.max_backoff_seconds,
        jitter_seconds=config.jitter_seconds,
        lease_seconds=config.lease_seconds,
    )
    service = MatchReevaluationOperationsService(
        SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine)
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        scheduled = list(executor.map(service.schedule, (schedule_command, schedule_command)))
    assert sum(result.created for result in scheduled) == 1
    assert len({result.job.job_id for result in scheduled}) == 1

    commands = (
        ClaimMatchReevaluationCommand(
            worker_id="matching-worker-a",
            claimed_at=run_at,
            user_id=command.user_id,
        ),
        ClaimMatchReevaluationCommand(
            worker_id="matching-worker-b",
            claimed_at=run_at,
            user_id=command.user_id,
        ),
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        claimed = list(executor.map(service.claim, commands))
    assert sum(result is not None for result in claimed) == 1


def test_matching_operational_cli_runs_one_page_and_one_job(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command, _, _ = _prepare_stale_match(postgresql_engine, reference_time, rules)
    monkeypatch.setenv(
        "JOB_HUNTER_DATABASE_URL",
        os.environ["JOB_HUNTER_TEST_DATABASE_URL"],
    )
    runner = CliRunner()

    scheduled = runner.invoke(
        app,
        [
            "schedule-matching-reevaluation",
            "--user-id",
            str(command.user_id),
        ],
    )
    worked = runner.invoke(
        app,
        [
            "run-matching-worker",
            "--user-id",
            str(command.user_id),
            "--worker-id",
            "matching-worker-cli",
        ],
    )

    assert scheduled.exit_code == 0, scheduled.output
    assert '"event":"matching_reevaluation_scheduled"' in scheduled.output
    assert '"scheduled_count":1' in scheduled.output
    assert worked.exit_code == 0, worked.output
    assert '"event":"matching_reevaluation_worker_run"' in worked.output
    assert '"status":"evaluated"' in worked.output


def test_evaluation_holds_profile_dependency_lock_until_commit(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, _, _ = _prepare_stale_match(postgresql_engine, reference_time, rules)
    profile_service = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(postgresql_engine))
    current_resume = profile_service.get_current_resume(command.user_id)
    scorer = _BlockingScorer()
    matching = MatchingService(
        SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine),
        scorer=scorer,
    )
    evaluation_command = command.model_copy(
        update={
            "evaluation_request_id": uuid4(),
            "evaluated_at": reference_time + timedelta(minutes=2),
        }
    )
    update_started = Event()

    def update_profile() -> ResumeVersionWriteResult:
        update_started.set()
        return profile_service.add_resume_version(
            AddResumeVersionCommand(
                user_id=command.user_id,
                recorded_at=reference_time + timedelta(minutes=3),
                actor="test-fixture",
                source=current_resume.source.model_copy(update={"content_sha256": "e" * 64}),
                content=current_resume.content.model_copy(
                    update={"professional_summary": "Terceiro resumo ficticio."}
                ),
            )
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        evaluation_future = executor.submit(matching.evaluate_opportunity, evaluation_command)
        assert scorer.started.wait(timeout=5)
        update_future = executor.submit(update_profile)
        assert update_started.wait(timeout=5)
        try:
            with pytest.raises(FutureTimeoutError):
                update_future.result(timeout=0.2)
        finally:
            scorer.release.set()
        evaluation = evaluation_future.result(timeout=5)
        updated = update_future.result(timeout=5)

    assert evaluation.evaluation.matching_input.resume_version_id == (
        current_resume.resume_version_id
    )
    assert updated.version.resume_version_id != current_resume.resume_version_id
