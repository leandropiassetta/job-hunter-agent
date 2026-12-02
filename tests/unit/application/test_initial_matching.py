"""Initial matching through the existing job queue (ADR-0027, decisions 2 and 3)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from job_hunter.application.catalog import CatalogService
from job_hunter.application.feed import InitialMatchingCandidate, InitialMatchingCursor
from job_hunter.application.matching import (
    EnsurePendingMatchCommand,
    EvaluateOpportunityCommand,
    EvaluateOpportunityResult,
    MatchingService,
)
from job_hunter.application.matching_errors import MatchingReferenceError
from job_hunter.application.matching_invalidation import (
    InspectMatchDependenciesCommand,
    MatchingInvalidationService,
)
from job_hunter.application.matching_operations import (
    ClaimMatchReevaluationCommand,
    CompleteMatchReevaluationCommand,
    MatchReevaluationOperationsService,
)
from job_hunter.application.matching_worker import (
    InitialMatchingScheduler,
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
    MatchingWorkerRunStatus,
)
from job_hunter.application.profile import AddResumeVersionCommand, ProfileService
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import MatchAnalysisStatus
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.operations import OperationalJobStatus
from job_hunter.infrastructure.catalog_memory_uow import InMemoryCatalogUnitOfWorkFactory
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.infrastructure.matching_memory_uow import InMemoryMatchingUnitOfWorkFactory
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.operational_memory_uow import (
    InMemoryOperationalUnitOfWorkFactory,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import InMemoryProfileUnitOfWorkFactory

_CONFIG = MatchingOperationsConfig(
    scan_batch_size=10,
    max_attempts=2,
    base_backoff_seconds=30,
    max_backoff_seconds=300,
    jitter_seconds=0,
    lease_seconds=60,
)


class _Candidates:
    """Test double of the candidate query: a fixed list honoring cursor and limit."""

    def __init__(self, candidates: list[InitialMatchingCandidate]) -> None:
        self.candidates = sorted(
            candidates,
            key=lambda item: (item.updated_at, item.opportunity_id),
            reverse=True,
        )

    def list_feed_users(self, *, after_user_id: UUID | None, limit: int) -> list[UUID]:
        raise NotImplementedError

    def list_initial_matching_candidates(
        self,
        user_id: UUID,
        *,
        after: InitialMatchingCursor | None,
        limit: int,
    ) -> list[InitialMatchingCandidate]:
        items = [
            item
            for item in self.candidates
            if after is None
            or (item.updated_at, item.opportunity_id) < (after.updated_at, after.opportunity_id)
        ]
        return items[:limit]


class _Setup:
    def __init__(self, reference_time: datetime, rules: BusinessRules, jobs: int = 1) -> None:
        self.reference_time = reference_time
        self.rules = rules
        self.profiles = InMemoryProfileRepository()
        self.catalog = InMemoryJobCatalogRepository()
        profile_command = build_local_profile_import(
            Path("config/profile_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
        ProfileService(InMemoryProfileUnitOfWorkFactory(self.profiles)).import_profile(
            profile_command
        )
        self.user_id = profile_command.user_id
        base_job = build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
        catalog_service = CatalogService(
            InMemoryCatalogUnitOfWorkFactory(self.profiles, self.catalog)
        )
        self.candidates: list[InitialMatchingCandidate] = []
        for index in range(jobs):
            imported = catalog_service.import_manual_job(
                base_job.model_copy(
                    update={
                        "idempotency_key": f"fictional-feed-{index}",
                        "recorded_at": reference_time + timedelta(seconds=index),
                    }
                )
            )
            self.candidates.append(
                InitialMatchingCandidate(
                    opportunity_id=imported.opportunity.opportunity_id,
                    opportunity_scope=imported.opportunity.scope,
                    updated_at=imported.opportunity.updated_at,
                )
            )
        self.factory = InMemoryMatchingUnitOfWorkFactory(
            profiles=self.profiles,
            catalog=self.catalog,
        )
        self.matching = MatchingService(self.factory)
        self.invalidation = MatchingInvalidationService(self.factory)
        self.operational = InMemoryOperationalUnitOfWorkFactory()
        self.operations = MatchReevaluationOperationsService(self.operational)
        self.query = _Candidates(self.candidates)

    def scheduler(self) -> InitialMatchingScheduler:
        return InitialMatchingScheduler(
            self.query,
            self.invalidation,
            self.matching,
            self.operations,
            _CONFIG,
        )

    def worker(
        self, at: datetime, rules: BusinessRules | None = None
    ) -> MatchingReevaluationWorker:
        return MatchingReevaluationWorker(
            self.invalidation,
            self.matching,
            self.operations,
            rules or self.rules,
            clock=lambda: at,
        )

    def fail_next_job(self, at: datetime) -> UUID:
        claimed = self.operations.claim(
            ClaimMatchReevaluationCommand(worker_id="worker-ficticio", claimed_at=at)
        )
        assert claimed is not None
        self.operations.complete(
            CompleteMatchReevaluationCommand(
                job_id=claimed.job.job_id,
                attempt_id=claimed.attempt.attempt_id,
                worker_id="worker-ficticio",
                finished_at=at,
                error_code="matching_reference",
                error_message="Falha ficticia.",
            )
        )
        return claimed.job.job_id


def test_new_opportunity_is_scheduled_and_evaluated_without_a_manual_command(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    candidate = setup.candidates[0]

    scheduled = setup.scheduler().schedule_user(
        user_id=setup.user_id,
        rules=rules,
        inspected_at=reference_time,
        quota=5,
    )
    pending = setup.factory.matches.get_match(setup.user_id, candidate.opportunity_id)
    jobs = setup.operational.matching_jobs.list_all()
    result = setup.worker(reference_time).run_once(
        worker_id="worker-ficticio",
        user_id=setup.user_id,
    )

    assert scheduled.scheduled_count == 1
    assert pending is not None
    assert pending.analysis_status is MatchAnalysisStatus.PENDING
    assert pending.current_evaluation_id is None
    assert len(jobs) == 1
    assert jobs[0].previous_evaluation_id is None
    assert jobs[0].causes == (MatchInvalidationCause.NOT_EVALUATED,)
    assert result.status is MatchingWorkerRunStatus.EVALUATED
    assert result.evaluation_created
    match = setup.factory.matches.get_match(setup.user_id, candidate.opportunity_id)
    assert match is not None
    assert match.analysis_status is MatchAnalysisStatus.COMPLETED
    assert match.current_evaluation_id is not None
    assert match.current_evaluation_id == result.evaluation_id
    assert result.job_id is not None
    attempts = setup.operational.matching_attempts.list_for_job(result.job_id)
    assert attempts[0].actual_causes == (MatchInvalidationCause.NOT_EVALUATED,)
    evaluation = setup.factory.matches.get_evaluation(setup.user_id, match.current_evaluation_id)
    assert evaluation is not None
    assert evaluation.matching_input.algorithm_version == "deterministic-scorer-5"


def test_repeated_scheduling_coalesces_the_same_dependencies(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    scheduler = setup.scheduler()

    first = scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )
    repeated = scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )

    assert first.scheduled_count == 1
    assert repeated.scheduled_count == 0
    assert repeated.coalesced_count == 1
    assert len(setup.operational.matching_jobs.list_all()) == 1


def test_concurrent_manual_evaluation_makes_the_initial_job_already_current(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    candidate = setup.candidates[0]
    setup.scheduler().schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )
    manual = setup.matching.evaluate_opportunity(
        EvaluateOpportunityCommand(
            evaluation_request_id=uuid4(),
            user_id=setup.user_id,
            opportunity_id=candidate.opportunity_id,
            opportunity_scope=candidate.opportunity_scope,
            evaluated_at=reference_time,
            rules=rules,
        )
    )

    result = setup.worker(reference_time).run_once(
        worker_id="worker-ficticio",
        user_id=setup.user_id,
    )

    assert result.status is MatchingWorkerRunStatus.ALREADY_CURRENT
    assert result.evaluation_id == manual.evaluation.evaluation_id
    assert not result.evaluation_created
    match = setup.factory.matches.get_match(setup.user_id, candidate.opportunity_id)
    assert match is not None
    assert len(setup.factory.matches.list_evaluations(setup.user_id, match.match_id)) == 1


def test_terminal_failure_is_not_repeated_with_the_same_dependencies(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    scheduler = setup.scheduler()
    scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )
    failed_job_id = setup.fail_next_job(reference_time)

    repeated = scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )

    job = setup.operational.matching_jobs.get(failed_job_id)
    assert job is not None
    assert job.status is OperationalJobStatus.FAILED
    assert repeated.scheduled_count == 0
    assert repeated.coalesced_count == 1
    assert len(setup.operational.matching_jobs.list_all()) == 1


def test_policy_change_after_terminal_failure_schedules_a_new_job(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    scheduler = setup.scheduler()
    scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )
    setup.fail_next_job(reference_time)
    changed_rules = rules.model_copy(update={"revision": rules.revision + 1})

    rescheduled = scheduler.schedule_user(
        user_id=setup.user_id,
        rules=changed_rules,
        inspected_at=reference_time,
        quota=5,
    )
    result = setup.worker(reference_time, changed_rules).run_once(
        worker_id="worker-ficticio",
        user_id=setup.user_id,
    )

    assert rescheduled.scheduled_count == 1
    assert result.status is MatchingWorkerRunStatus.EVALUATED


def test_freshness_band_change_after_terminal_failure_schedules_a_new_job(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    candidate = setup.candidates[0]
    later = reference_time + timedelta(days=400)

    def desired_sha(at: datetime) -> str:
        return setup.invalidation.inspect_initial(
            InspectMatchDependenciesCommand(
                user_id=setup.user_id,
                opportunity_id=candidate.opportunity_id,
                opportunity_scope=candidate.opportunity_scope,
                inspected_at=at,
                rules=rules,
            )
        ).desired_snapshot.freshness_rule_id

    assert desired_sha(reference_time) != desired_sha(later)
    scheduler = setup.scheduler()
    scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )
    setup.fail_next_job(reference_time)

    rescheduled = scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=later, quota=5
    )

    assert rescheduled.scheduled_count == 1
    assert len(setup.operational.matching_jobs.list_all()) == 2


def test_algorithm_change_changes_the_initial_job_identity(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    candidate = setup.candidates[0]

    def desired(algorithm_version: str) -> str:
        return setup.invalidation.inspect_initial(
            InspectMatchDependenciesCommand(
                user_id=setup.user_id,
                opportunity_id=candidate.opportunity_id,
                opportunity_scope=candidate.opportunity_scope,
                inspected_at=reference_time,
                rules=rules,
                algorithm_version=algorithm_version,
            )
        ).desired_snapshot.dependency_sha256

    # The scheduler keys jobs by this hash, so a new algorithm yields a new job
    # even after a terminal failure with the previous one.
    assert desired("deterministic-scorer-5") != desired("deterministic-scorer-ficticio")


def test_failed_candidates_do_not_block_others_and_quota_counts_created_jobs(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules, jobs=3)
    scheduler = setup.scheduler()
    newest = setup.query.candidates[0]
    only_newest = _Candidates([newest])
    InitialMatchingScheduler(
        only_newest, setup.invalidation, setup.matching, setup.operations, _CONFIG
    ).schedule_user(user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5)
    setup.fail_next_job(reference_time)

    first = scheduler.schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=1
    )
    second = scheduler.schedule_user(
        user_id=setup.user_id,
        rules=rules,
        inspected_at=reference_time,
        quota=1,
        after=first.next_cursor,
    )
    wrapped = scheduler.schedule_user(
        user_id=setup.user_id,
        rules=rules,
        inspected_at=reference_time,
        quota=1,
        after=second.next_cursor,
    )

    assert first.coalesced_count == 1
    assert first.scheduled_count == 1
    assert first.next_cursor == setup.query.candidates[1].cursor
    assert second.scheduled_count == 1
    assert second.next_cursor is None
    # The double does not exclude active jobs (the SQL query does), so after the
    # wrap all three candidates coalesce and no job is created.
    assert wrapped.scheduled_count == 0
    assert wrapped.coalesced_count == 3
    scheduled_ids = {job.opportunity_id for job in setup.operational.matching_jobs.list_all()}
    assert scheduled_ids == {item.opportunity_id for item in setup.candidates}


def test_zero_quota_schedules_nothing(reference_time: datetime, rules: BusinessRules) -> None:
    setup = _Setup(reference_time, rules)

    result = setup.scheduler().schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=0
    )

    assert result.scanned_count == 0
    assert setup.operational.matching_jobs.list_all() == []


def test_another_users_private_candidate_is_rejected(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    foreign = InitialMatchingCandidate(
        opportunity_id=setup.candidates[0].opportunity_id,
        opportunity_scope=CatalogScope.private(uuid4()),
        updated_at=reference_time,
    )

    result = InitialMatchingScheduler(
        _Candidates([foreign]), setup.invalidation, setup.matching, setup.operations, _CONFIG
    ).schedule_user(user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5)

    assert result.scheduled_count == 0
    assert [error.code for error in result.errors] == ["matching_reference"]
    assert setup.operational.matching_jobs.list_all() == []
    with pytest.raises(MatchingReferenceError):
        setup.matching.ensure_pending_match(
            EnsurePendingMatchCommand(
                user_id=setup.user_id,
                opportunity_id=foreign.opportunity_id,
                opportunity_scope=foreign.opportunity_scope,
                recorded_at=reference_time,
            )
        )


def test_reevaluation_scan_skips_pending_matches(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    setup.scheduler().schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )

    scan = MatchingReevaluationScheduler(
        setup.invalidation, setup.operations, _CONFIG
    ).schedule_user(user_id=setup.user_id, rules=rules, inspected_at=reference_time)

    assert scan.scanned_count == 1
    assert scan.unevaluated_count == 1
    assert scan.errors == ()
    assert scan.scheduled_count == 0


def test_dependency_race_during_initial_evaluation_schedules_a_retry(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    setup = _Setup(reference_time, rules)
    setup.scheduler().schedule_user(
        user_id=setup.user_id, rules=rules, inspected_at=reference_time, quota=5
    )
    profiles = setup.profiles
    user_id = setup.user_id

    class _RacingMatching(MatchingService):
        def evaluate_opportunity(
            self, command: EvaluateOpportunityCommand
        ) -> EvaluateOpportunityResult:
            _add_resume_version(profiles, user_id=user_id, reference_time=reference_time)
            return super().evaluate_opportunity(command)

    result = MatchingReevaluationWorker(
        setup.invalidation,
        _RacingMatching(setup.factory),
        setup.operations,
        rules,
        clock=lambda: reference_time,
    ).run_once(worker_id="worker-ficticio", user_id=setup.user_id)

    assert result.status is MatchingWorkerRunStatus.RETRY_SCHEDULED
    assert result.error_code == "matching_concurrency"
    match = setup.factory.matches.get_match(setup.user_id, setup.candidates[0].opportunity_id)
    assert match is not None
    assert match.current_evaluation_id is None


def _add_resume_version(
    profiles: InMemoryProfileRepository,
    *,
    user_id: UUID,
    reference_time: datetime,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory(profiles))
    current = service.get_current_resume(user_id)
    service.add_resume_version(
        AddResumeVersionCommand(
            user_id=user_id,
            recorded_at=reference_time,
            actor="test-fixture",
            source=current.source.model_copy(update={"content_sha256": "f" * 64}),
            content=current.content.model_copy(
                update={"professional_summary": "Resumo ficticio revisado."}
            ),
        )
    )
