"""Transactional matching service tests with fictitious in-memory state."""

from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from job_hunter.application.catalog import CatalogService
from job_hunter.application.matching import (
    EvaluateOpportunityCommand,
    MatchingService,
)
from job_hunter.application.matching_errors import MatchingConflictError
from job_hunter.application.matching_projection import (
    project_candidate_profile,
    project_job_posting,
)
from job_hunter.application.profile import ProfileService
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import EvidenceType, MatchAnalysisStatus, MatchRecommendation
from job_hunter.domain.profile import ProfileSnapshot, ResumeContent, ResumeSkill
from job_hunter.infrastructure.catalog_memory_uow import (
    InMemoryCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.infrastructure.matching_memory_uow import (
    InMemoryMatchingUnitOfWorkFactory,
)
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import InMemoryProfileUnitOfWorkFactory


def _prepared_matching(
    reference_time: datetime,
    rules: BusinessRules,
    *,
    resume: ResumeContent | None = None,
    job: SourcePostingContent | None = None,
) -> tuple[
    MatchingService,
    EvaluateOpportunityCommand,
    InMemoryMatchingUnitOfWorkFactory,
]:
    profiles = InMemoryProfileRepository()
    catalog = InMemoryJobCatalogRepository()
    profile_command = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    if resume is not None:
        profile_command = profile_command.model_copy(update={"resume": resume})
    ProfileService(InMemoryProfileUnitOfWorkFactory(profiles)).import_profile(profile_command)
    job_command = build_local_manual_job_import(
        Path("config/manual_job_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    if job is not None:
        job_command = job_command.model_copy(update={"content": job})
    imported_job = CatalogService(
        InMemoryCatalogUnitOfWorkFactory(profiles, catalog)
    ).import_manual_job(job_command)
    factory = InMemoryMatchingUnitOfWorkFactory(
        profiles=profiles,
        catalog=catalog,
    )
    return (
        MatchingService(factory),
        EvaluateOpportunityCommand(
            evaluation_request_id=uuid4(),
            user_id=profile_command.user_id,
            opportunity_id=imported_job.opportunity.opportunity_id,
            opportunity_scope=imported_job.opportunity.scope,
            evaluated_at=reference_time,
            rules=rules,
        ),
        factory,
    )


def test_matching_is_idempotent_and_reevaluation_is_append_only(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    service, command, factory = _prepared_matching(reference_time, rules)

    first = service.evaluate_opportunity(command)
    repeated = service.evaluate_opportunity(
        command.model_copy(update={"evaluated_at": reference_time + timedelta(hours=1)})
    )
    second = service.evaluate_opportunity(
        command.model_copy(
            update={
                "evaluation_request_id": uuid4(),
                "evaluated_at": reference_time + timedelta(hours=1),
            }
        )
    )

    assert first.created
    assert not repeated.created
    assert repeated.evaluation == first.evaluation
    assert second.created
    assert second.match.match_id == first.match.match_id
    assert second.match.current_evaluation_id == second.evaluation.evaluation_id
    assert second.match.analysis_status is MatchAnalysisStatus.COMPLETED
    assert second.evaluation.matching_input.resume_version_id
    assert second.evaluation.matching_input.preference_version_id
    assert second.evaluation.matching_input.freshness_rule_id
    assert second.evaluation.matching_input.evidence[0].payload_sha256
    assert len(factory.matches.list_evaluations(command.user_id, first.match.match_id)) == 2
    assert len(factory.policies._policies) == 1


def test_old_request_cannot_masquerade_as_current_result(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    service, command, _ = _prepared_matching(reference_time, rules)
    service.evaluate_opportunity(command)
    service.evaluate_opportunity(
        command.model_copy(
            update={
                "evaluation_request_id": uuid4(),
                "evaluated_at": reference_time + timedelta(minutes=1),
            }
        )
    )

    with pytest.raises(MatchingConflictError, match="no longer identifies"):
        service.evaluate_opportunity(command)


def test_backend_job_with_another_stack_remains_eligible(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    base_profile = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    updated_skills = (
        base_profile.resume.skills[0].model_copy(
            update={
                "skill": "Go",
                "professionally_validated": True,
            }
        ),
        ResumeSkill(
            skill="APIs",
            evidence_type=EvidenceType.PROFESSIONAL,
            professionally_validated=True,
        ),
        ResumeSkill(
            skill="microsservicos",
            evidence_type=EvidenceType.PROFESSIONAL,
            professionally_validated=True,
        ),
    )
    resume = base_profile.resume.model_copy(update={"skills": updated_skills})
    base_job = build_local_manual_job_import(
        Path("config/manual_job_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    job = base_job.content.model_copy(
        update={
            "title": "Backend Engineer C#",
            "description": (
                "Backend em C# com APIs, microsservicos, PostgreSQL, Docker e testes automatizados."
            ),
            "requirements": ("C#", "APIs", "microsservicos"),
        }
    )
    service, command, _ = _prepared_matching(
        reference_time,
        rules,
        resume=resume,
        job=job,
    )

    result = service.evaluate_opportunity(command)

    assert result.evaluation.overall_score > 0
    assert result.evaluation.recommendation is not MatchRecommendation.NOT_RECOMMENDED
    assert result.evaluation.recommended_despite_stack_difference
    assert any(
        reason.rule_id == "gap.required-technology-unproven"
        for reason in result.evaluation.score_reasons
    )
    assert any(
        reason.rule_id.startswith("transferability.") for reason in result.evaluation.score_reasons
    )


def test_projections_keep_missing_catalog_values_unknown(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    _, command, factory = _prepared_matching(reference_time, rules)
    profiles = factory.profiles
    catalog = factory.catalog
    user = profiles.get_user(command.user_id)
    assert user is not None
    assert user.active_resume_version_id is not None
    assert user.active_preference_version_id is not None
    resume = profiles.get_resume_version(command.user_id, user.active_resume_version_id)
    preferences = profiles.get_preference_version(
        command.user_id,
        user.active_preference_version_id,
    )
    assert resume is not None
    assert preferences is not None
    candidate = project_candidate_profile(
        ProfileSnapshot(user=user, resume=resume, preferences=preferences)
    )
    opportunity = catalog.get_opportunity(
        command.opportunity_scope,
        command.opportunity_id,
    )
    assert opportunity is not None
    posting = catalog.get_posting(
        command.opportunity_scope,
        opportunity.source_posting_ids[0],
    )
    assert posting is not None
    observation = catalog.get_observation(
        command.opportunity_scope,
        posting.current_observation_id,
    )
    assert observation is not None
    missing = observation.model_copy(
        update={
            "original_url": None,
            "content": observation.content.model_copy(
                update={"country_code": None, "city": None, "region": None}
            ),
        }
    )
    projected = project_job_posting(
        opportunity,
        [posting.model_copy(update={"original_url": None})],
        [missing],
    )

    assert candidate.profile_id == str(command.user_id)
    assert projected.location.country_code is None
    assert projected.location.city is None
    assert projected.observations[0].original_url is None
    assert projected.relocation_required is None


def test_match_identifier_is_tenant_scoped(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    service, command, _ = _prepared_matching(reference_time, rules)
    result = service.evaluate_opportunity(command)

    assert result.match.user_id == UUID("00000000-0000-4000-8000-000000000001")


def test_same_policy_revision_cannot_change_rules(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    service, command, _ = _prepared_matching(reference_time, rules)
    service.evaluate_opportunity(command)
    changed_language_rules = rules.job_language.model_copy(
        update={"other_language_priority_bonus": 1}
    )
    changed_rules = rules.model_copy(update={"job_language": changed_language_rules})

    with pytest.raises(MatchingConflictError, match="different rules"):
        service.evaluate_opportunity(
            command.model_copy(
                update={
                    "evaluation_request_id": uuid4(),
                    "evaluated_at": reference_time + timedelta(minutes=1),
                    "rules": changed_rules,
                }
            )
        )
