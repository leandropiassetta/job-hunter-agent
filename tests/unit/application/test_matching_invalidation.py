"""Versioned matching invalidation and one-shot worker tests."""

from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from job_hunter.application.catalog import CatalogService
from job_hunter.application.matching import (
    EvaluateOpportunityCommand,
    MatchingService,
    dependency_snapshot_from_evaluation,
    match_invalidation_causes,
)
from job_hunter.application.matching_errors import MatchingConcurrencyError
from job_hunter.application.matching_invalidation import (
    InspectMatchDependenciesCommand,
    MatchingInvalidationService,
)
from job_hunter.application.matching_operations import (
    MatchReevaluationOperationsService,
)
from job_hunter.application.matching_worker import (
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
    MatchingWorkerRunStatus,
)
from job_hunter.application.profile import AddResumeVersionCommand, ProfileService
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.domain.matching import MatchInvalidationCause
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


def _prepared_match(
    reference_time: datetime,
    rules: BusinessRules,
) -> tuple[
    EvaluateOpportunityCommand,
    MatchingService,
    MatchingInvalidationService,
    InMemoryMatchingUnitOfWorkFactory,
    InMemoryProfileRepository,
]:
    profiles = InMemoryProfileRepository()
    catalog = InMemoryJobCatalogRepository()
    profile_command = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    ProfileService(InMemoryProfileUnitOfWorkFactory(profiles)).import_profile(profile_command)
    imported_job = CatalogService(
        InMemoryCatalogUnitOfWorkFactory(profiles, catalog)
    ).import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
    )
    factory = InMemoryMatchingUnitOfWorkFactory(profiles=profiles, catalog=catalog)
    command = EvaluateOpportunityCommand(
        evaluation_request_id=uuid4(),
        user_id=profile_command.user_id,
        opportunity_id=imported_job.opportunity.opportunity_id,
        opportunity_scope=imported_job.opportunity.scope,
        evaluated_at=reference_time,
        rules=rules,
    )
    matching = MatchingService(factory)
    matching.evaluate_opportunity(command)
    return (
        command,
        matching,
        MatchingInvalidationService(factory),
        factory,
        profiles,
    )


def _add_resume_version(
    profiles: InMemoryProfileRepository,
    *,
    user_id: UUID,
    reference_time: datetime,
) -> UUID:
    current = ProfileService(InMemoryProfileUnitOfWorkFactory(profiles)).get_current_resume(user_id)
    result = ProfileService(InMemoryProfileUnitOfWorkFactory(profiles)).add_resume_version(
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
    return result.version.resume_version_id


def test_current_dependencies_do_not_schedule_work(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, _, invalidation, _, _ = _prepared_match(reference_time, rules)

    decision = invalidation.inspect(
        InspectMatchDependenciesCommand(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            opportunity_scope=command.opportunity_scope,
            inspected_at=reference_time,
            rules=rules,
        )
    )

    assert not decision.stale
    assert decision.causes == ()
    assert decision.current_snapshot == decision.desired_snapshot


def test_dependency_diff_reports_each_auditable_cause(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, _, invalidation, _, _ = _prepared_match(reference_time, rules)
    current = invalidation.inspect(
        InspectMatchDependenciesCommand(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            opportunity_scope=command.opportunity_scope,
            inspected_at=reference_time,
            rules=rules,
        )
    ).current_snapshot
    desired = type(current).create(
        user_id=current.user_id,
        opportunity_id=current.opportunity_id,
        opportunity_scope=current.opportunity_scope,
        resume_version_id=uuid4(),
        preference_version_id=uuid4(),
        scoring_policy_version_id=uuid4(),
        algorithm_version="deterministic-scorer-next-test",
        freshness_rule_id="freshness.changed-for-test",
        evidence=(
            current.evidence[0].model_copy(
                update={
                    "source_posting_observation_id": uuid4(),
                    "payload_sha256": "e" * 64,
                }
            ),
        ),
    )

    causes = match_invalidation_causes(current, desired)

    # not_evaluated marks initial matching (ADR-0027); it is never a dependency diff.
    assert set(causes) == set(MatchInvalidationCause) - {MatchInvalidationCause.NOT_EVALUATED}


def test_expected_snapshot_detects_profile_race_before_scoring(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, matching, invalidation, factory, profiles = _prepared_match(reference_time, rules)
    decision = invalidation.inspect(
        InspectMatchDependenciesCommand(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            opportunity_scope=command.opportunity_scope,
            inspected_at=reference_time,
            rules=rules,
        )
    )
    _add_resume_version(
        profiles,
        user_id=command.user_id,
        reference_time=reference_time + timedelta(minutes=1),
    )

    with pytest.raises(MatchingConcurrencyError, match="dependencies changed"):
        matching.evaluate_opportunity(
            command.model_copy(
                update={
                    "evaluation_request_id": uuid4(),
                    "evaluated_at": reference_time + timedelta(minutes=2),
                    "expected_dependency_sha256": (decision.desired_snapshot.dependency_sha256),
                }
            )
        )

    assert len(factory.matches.list_evaluations(command.user_id, decision.match.match_id)) == 1


def test_scheduler_and_worker_append_only_for_stale_existing_match(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    command, matching, invalidation, factory, profiles = _prepared_match(
        reference_time,
        rules,
    )
    next_time = reference_time + timedelta(minutes=1)
    new_resume_id = _add_resume_version(
        profiles,
        user_id=command.user_id,
        reference_time=next_time,
    )
    operational_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = MatchReevaluationOperationsService(operational_factory)
    scheduler = MatchingReevaluationScheduler(
        invalidation,
        operations,
        MatchingOperationsConfig(
            scan_batch_size=100,
            max_attempts=3,
            base_backoff_seconds=30,
            max_backoff_seconds=300,
            jitter_seconds=0,
            lease_seconds=60,
        ),
    )

    scheduled = scheduler.schedule_user(
        user_id=command.user_id,
        rules=rules,
        inspected_at=next_time,
    )
    repeated = scheduler.schedule_user(
        user_id=command.user_id,
        rules=rules,
        inspected_at=next_time,
    )
    worker_result = MatchingReevaluationWorker(
        invalidation,
        matching,
        operations,
        rules,
        clock=lambda: next_time,
    ).run_once(worker_id="matching-worker-fictitious", user_id=command.user_id)
    current = scheduler.schedule_user(
        user_id=command.user_id,
        rules=rules,
        inspected_at=next_time,
    )

    assert scheduled.scanned_count == 1
    assert scheduled.stale_count == 1
    assert scheduled.scheduled_count == 1
    assert repeated.coalesced_count == 1
    assert worker_result.status is MatchingWorkerRunStatus.EVALUATED
    assert worker_result.evaluation_created
    assert worker_result.job_id is not None
    assert current.current_count == 1
    assert current.scheduled_count == 0
    current_decision = invalidation.inspect(
        InspectMatchDependenciesCommand(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            opportunity_scope=command.opportunity_scope,
            inspected_at=next_time,
            rules=rules,
        )
    )
    evaluations = factory.matches.list_evaluations(
        command.user_id,
        current_decision.match.match_id,
    )
    assert len(evaluations) == 2
    assert evaluations[-1].matching_input.resume_version_id == new_resume_id
    assert dependency_snapshot_from_evaluation(evaluations[-1]).dependency_sha256
    attempts = operational_factory.matching_attempts.list_for_job(worker_result.job_id)
    assert attempts[0].actual_causes == (MatchInvalidationCause.RESUME_VERSION_CHANGED,)


def test_policy_revision_four_reevaluates_and_keeps_the_previous_evaluation(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    # ADR-0026, decision 6: existing invalidation, no new mechanism.
    previous_rules = BusinessRules.model_validate(
        {**rules.model_dump(mode="python"), "revision": 3}
    )
    command, matching, invalidation, factory, _ = _prepared_match(reference_time, previous_rules)
    next_time = reference_time + timedelta(minutes=1)
    operational_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = MatchReevaluationOperationsService(operational_factory)
    scheduler = MatchingReevaluationScheduler(
        invalidation,
        operations,
        MatchingOperationsConfig(
            scan_batch_size=100,
            max_attempts=3,
            base_backoff_seconds=30,
            max_backoff_seconds=300,
            jitter_seconds=0,
            lease_seconds=60,
        ),
    )

    scheduled = scheduler.schedule_user(
        user_id=command.user_id, rules=rules, inspected_at=next_time
    )
    result = MatchingReevaluationWorker(
        invalidation, matching, operations, rules, clock=lambda: next_time
    ).run_once(worker_id="matching-worker-fictitious", user_id=command.user_id)

    assert scheduled.stale_count == 1
    assert result.evaluation_created and result.job_id is not None
    decision = invalidation.inspect(
        InspectMatchDependenciesCommand(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            opportunity_scope=command.opportunity_scope,
            inspected_at=next_time,
            rules=rules,
        )
    )
    evaluations = factory.matches.list_evaluations(command.user_id, decision.match.match_id)
    with factory() as unit_of_work:
        revisions = [
            unit_of_work.policies.get(item.matching_input.scoring_policy_version_id)
            for item in evaluations
        ]
    assert [item.revision for item in revisions if item is not None] == [3, 4]
    assert {item.matching_input.algorithm_version for item in evaluations} == {
        "deterministic-scorer-5"
    }
    assert evaluations[-1].interview_potential_heuristic is None
    attempts = operational_factory.matching_attempts.list_for_job(result.job_id)
    assert attempts[0].actual_causes == (MatchInvalidationCause.SCORING_POLICY_CHANGED,)

    previous_algorithm = decision.current_snapshot
    assert previous_algorithm is not None
    stale = type(previous_algorithm).create(
        **{
            **{
                name: getattr(previous_algorithm, name)
                for name in (
                    "user_id",
                    "opportunity_id",
                    "opportunity_scope",
                    "resume_version_id",
                    "preference_version_id",
                    "scoring_policy_version_id",
                    "freshness_rule_id",
                    "evidence",
                )
            },
            "algorithm_version": "deterministic-scorer-4",
        }
    )
    assert match_invalidation_causes(stale, previous_algorithm) == (
        MatchInvalidationCause.ALGORITHM_CHANGED,
    )
