"""Tests for in-memory SaaS repository adapters."""

import hashlib
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import AnyHttpUrl

from job_hunter.application.catalog_errors import (
    CatalogConflictError,
    CatalogDuplicateError,
)
from job_hunter.domain.applications import Application, ApplicationTransition
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
    SourceSyncState,
)
from job_hunter.domain.enums import (
    ApplicationStatus,
    ConfidenceLevel,
    JobAvailability,
    MatchAnalysisStatus,
    MatchRecommendation,
    PriorityLevel,
    RuleCategory,
    SourceAccessMethod,
)
from job_hunter.domain.matching import (
    MatchEvaluation,
    MatchEvaluationEvidence,
    MatchEvaluationInput,
    MatchScoreComponent,
    MatchScoreReason,
    UserJobMatch,
)
from job_hunter.infrastructure.memory_repositories import (
    InMemoryApplicationRepository,
    InMemoryJobCatalogRepository,
    InMemorySourceSyncStateRepository,
    InMemoryUserJobMatchRepository,
)


def _observation(
    source_posting_id: UUID,
    reference_time: datetime,
    *,
    source_name: str,
    content_hash: str,
) -> SourcePostingObservation:
    return SourcePostingObservation(
        source_posting_id=source_posting_id,
        observed_at=reference_time,
        original_url=AnyHttpUrl(f"https://{source_name}.example.test/jobs/{source_posting_id}"),
        source_reference=source_name,
        payload_sha256=hashlib.sha256(content_hash.encode()).hexdigest(),
        ingestion_method=SourceAccessMethod.PUBLIC_PAGE,
        adapter_version="mock-1",
        schema_version="1",
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Software Engineer Ficticio",
            company="Empresa Ficticia",
            description="Descricao integral e ficticia da oportunidade.",
        ),
    )


def _save_posting(
    repository: InMemoryJobCatalogRepository,
    reference_time: datetime,
    *,
    source_id: str,
    original_id: str,
    scope: CatalogScope | None = None,
) -> SourcePosting:
    posting_scope = scope or CatalogScope.shared()
    source_posting_id = uuid4()
    observation = _observation(
        source_posting_id,
        reference_time,
        source_name=source_id,
        content_hash=f"hash-{source_id}-{original_id}",
    )
    posting = SourcePosting(
        source_posting_id=source_posting_id,
        scope=posting_scope,
        source_id=source_id,
        original_id=original_id,
        original_url=observation.original_url,
        first_discovered_at=reference_time,
        last_observed_at=reference_time,
        last_confirmed_open_at=reference_time,
        availability=JobAvailability.OPEN,
        current_observation_id=observation.observation_id,
    )
    repository.save_observation(observation)
    repository.save_posting(posting)
    return posting


def _evaluation(
    match_id: UUID,
    user_id: UUID,
    opportunity_id: UUID,
    reference_time: datetime,
    *,
    score: float,
) -> MatchEvaluation:
    matching_input = MatchEvaluationInput.create(
        user_id=user_id,
        opportunity_id=opportunity_id,
        opportunity_scope=CatalogScope.shared(),
        resume_version_id=uuid4(),
        preference_version_id=uuid4(),
        scoring_policy_version_id=uuid4(),
        algorithm_version="fictitious-scorer-1",
        reference_time=reference_time,
        evidence=(
            MatchEvaluationEvidence(
                source_posting_id=uuid4(),
                source_posting_observation_id=uuid4(),
                payload_sha256="a" * 64,
            ),
        ),
    )
    return MatchEvaluation(
        evaluation_request_id=uuid4(),
        match_id=match_id,
        user_id=user_id,
        opportunity_id=opportunity_id,
        opportunity_scope=CatalogScope.shared(),
        matching_input=matching_input,
        evaluated_at=reference_time,
        overall_score=score,
        score_components=(
            MatchScoreComponent(component_id="direct_fit", score=score),
            MatchScoreComponent(component_id="transferability", score=score),
        ),
        interview_potential_heuristic=score,
        priority=PriorityLevel.HIGH,
        recommendation=MatchRecommendation.RECOMMENDED,
        summary="Avaliacao ficticia e explicavel.",
        score_reasons=(
            MatchScoreReason(
                rule_id="fictitious-rule",
                category=RuleCategory.DIRECT_FIT,
                impact=score,
                explanation="Regra inteiramente ficticia.",
            ),
        ),
        confidence=ConfidenceLevel.MEDIUM,
        confidence_reasons=("Confianca ficticia para teste.",),
    )


def _application(
    user_id: UUID,
    opportunity_id: UUID,
    reference_time: datetime,
) -> Application:
    application_id = uuid4()
    transition = ApplicationTransition(
        application_id=application_id,
        previous_status=None,
        new_status=ApplicationStatus.PLANNED,
        changed_at=reference_time,
        actor_component="application-orchestrator",
        reason="Candidatura ficticia planejada.",
    )
    return Application(
        application_id=application_id,
        user_id=user_id,
        opportunity_id=opportunity_id,
        status=ApplicationStatus.PLANNED,
        created_at=reference_time,
        updated_at=reference_time,
        transitions=(transition,),
    )


def test_catalog_identity_is_source_and_original_id(
    reference_time: datetime,
) -> None:
    repository = InMemoryJobCatalogRepository()
    first = _save_posting(
        repository,
        reference_time,
        source_id="linkedin-ficticio",
        original_id="job-100",
    )
    duplicate_identity = _save_posting(
        InMemoryJobCatalogRepository(),
        reference_time,
        source_id="linkedin-ficticio",
        original_id="job-100",
    )
    duplicate_observation = _observation(
        duplicate_identity.source_posting_id,
        reference_time,
        source_name="linkedin-ficticio",
        content_hash="different-record",
    )
    repository.save_observation(duplicate_observation)
    duplicate_identity = duplicate_identity.model_copy(
        update={
            "current_observation_id": duplicate_observation.observation_id,
        }
    )

    with pytest.raises(CatalogDuplicateError, match="already identify another posting"):
        repository.save_posting(duplicate_identity)

    loaded = repository.get_posting_by_identity(
        CatalogScope.shared(),
        "linkedin-ficticio",
        "job-100",
    )
    assert loaded is not None
    assert loaded.source_posting_id == first.source_posting_id


def test_catalog_preserves_observation_versions(
    reference_time: datetime,
) -> None:
    repository = InMemoryJobCatalogRepository()
    posting = _save_posting(
        repository,
        reference_time,
        source_id="public-source",
        original_id="job-200",
    )
    later = reference_time + timedelta(minutes=1)
    second = _observation(
        posting.source_posting_id,
        later,
        source_name="public-source",
        content_hash="changed-content",
    )
    repository.save_observation(second)
    updated = posting.model_copy(
        update={
            "current_observation_id": second.observation_id,
            "last_observed_at": later,
        }
    )
    repository.save_posting(updated)

    scope = CatalogScope.shared()
    assert len(repository.list_observations(scope, posting.source_posting_id)) == 2
    assert repository.get_observation(scope, second.observation_id) is not None
    assert repository.get_posting(scope, posting.source_posting_id) == updated
    with pytest.raises(CatalogConflictError, match="cannot move backwards"):
        repository.save_posting(posting)


def test_catalog_current_projection_must_match_its_observation(
    reference_time: datetime,
) -> None:
    repository = InMemoryJobCatalogRepository()
    posting = _save_posting(
        repository,
        reference_time,
        source_id="public-source",
        original_id="job-projection",
    )

    with pytest.raises(CatalogConflictError, match="availability must match"):
        repository.save_posting(posting.model_copy(update={"availability": JobAvailability.CLOSED}))
    with pytest.raises(CatalogConflictError, match="URL must match"):
        repository.save_posting(
            posting.model_copy(
                update={
                    "original_url": AnyHttpUrl("https://public-source.example.test/jobs/different")
                }
            )
        )
    with pytest.raises(CatalogConflictError, match="requires open confirmation"):
        repository.save_posting(
            posting.model_copy(update={"last_observed_at": reference_time + timedelta(minutes=1)})
        )


def test_opportunity_groups_channels_without_deleting_postings(
    reference_time: datetime,
) -> None:
    repository = InMemoryJobCatalogRepository()
    linkedin = _save_posting(
        repository,
        reference_time,
        source_id="linkedin-ficticio",
        original_id="job-300",
    )
    indeed = _save_posting(
        repository,
        reference_time,
        source_id="indeed-ficticio",
        original_id="job-987",
    )
    opportunity = Opportunity(
        scope=CatalogScope.shared(),
        source_posting_ids=(linkedin.source_posting_id, indeed.source_posting_id),
        created_at=reference_time,
        updated_at=reference_time,
        deduplication_confidence=ConfidenceLevel.MEDIUM,
        deduplication_reasons=("Mesma empresa, destino e requisicao em fixture ficticia.",),
        human_review_required=True,
    )
    repository.save_opportunity(opportunity)

    loaded = repository.get_opportunity(
        CatalogScope.shared(),
        opportunity.opportunity_id,
    )
    assert loaded is not None
    assert len(loaded.source_posting_ids) == 2
    assert len(repository.list_postings(CatalogScope.shared())) == 2
    with pytest.raises(CatalogConflictError, match="source posting history is append-only"):
        repository.save_opportunity(
            opportunity.model_copy(update={"source_posting_ids": (linkedin.source_posting_id,)})
        )


def test_user_matches_are_isolated_for_the_same_opportunity(
    reference_time: datetime,
) -> None:
    repository = InMemoryUserJobMatchRepository()
    opportunity_id = uuid4()
    users = (uuid4(), uuid4())

    for index, user_id in enumerate(users):
        match_id = uuid4()
        evaluation = _evaluation(
            match_id,
            user_id,
            opportunity_id,
            reference_time,
            score=90 - index * 30,
        )
        match = UserJobMatch(
            match_id=match_id,
            user_id=user_id,
            opportunity_id=opportunity_id,
            opportunity_scope=CatalogScope.shared(),
            analysis_status=MatchAnalysisStatus.COMPLETED,
            recommendation=evaluation.recommendation,
            current_evaluation_id=evaluation.evaluation_id,
            created_at=reference_time,
            updated_at=reference_time,
        )
        repository.save_evaluation(evaluation)
        repository.save_match(match)

    assert len(repository.list_matches(users[0])) == 1
    assert len(repository.list_matches(users[1])) == 1
    first = repository.list_matches(users[0])[0]
    second = repository.list_matches(users[1])[0]
    assert first.match_id != second.match_id
    assert first.current_evaluation_id is not None
    assert repository.get_evaluation(users[1], first.current_evaluation_id) is None
    current = repository.get_evaluation(users[0], first.current_evaluation_id)
    assert current is not None
    assert repository.list_evaluations(users[0], first.match_id) == [current]


def test_match_retries_are_idempotent_and_reevaluation_is_append_only(
    reference_time: datetime,
) -> None:
    repository = InMemoryUserJobMatchRepository()
    user_id = uuid4()
    opportunity_id = uuid4()
    match_id = uuid4()
    first = _evaluation(
        match_id,
        user_id,
        opportunity_id,
        reference_time,
        score=70,
    )
    first_match = UserJobMatch(
        match_id=match_id,
        user_id=user_id,
        opportunity_id=opportunity_id,
        opportunity_scope=CatalogScope.shared(),
        analysis_status=MatchAnalysisStatus.COMPLETED,
        recommendation=first.recommendation,
        current_evaluation_id=first.evaluation_id,
        created_at=reference_time,
        updated_at=reference_time,
    )
    repository.save_evaluation(first)
    repository.save_evaluation(first)
    repository.save_match(first_match)

    later = reference_time + timedelta(minutes=1)
    second = _evaluation(
        match_id,
        user_id,
        opportunity_id,
        later,
        score=80,
    )
    repository.save_evaluation(second)
    repository.save_match(
        first_match.model_copy(
            update={
                "current_evaluation_id": second.evaluation_id,
                "recommendation": second.recommendation,
                "updated_at": later,
            }
        )
    )

    assert (
        repository.get_evaluation_by_request(
            user_id,
            first.evaluation_request_id,
        )
        == first
    )
    assert repository.list_evaluations(user_id, match_id) == [first, second]
    with pytest.raises(ValueError, match="request cannot create multiple"):
        repository.save_evaluation(
            second.model_copy(
                update={
                    "evaluation_id": uuid4(),
                    "evaluation_request_id": first.evaluation_request_id,
                }
            )
        )
    other_user_id = uuid4()
    other_user_evaluation = _evaluation(
        uuid4(),
        other_user_id,
        opportunity_id,
        reference_time,
        score=60,
    ).model_copy(update={"evaluation_request_id": first.evaluation_request_id})
    repository.save_evaluation(other_user_evaluation)
    assert (
        repository.get_evaluation_by_request(
            other_user_id,
            first.evaluation_request_id,
        )
        == other_user_evaluation
    )


def test_application_and_sync_state_repositories_preserve_separate_state(
    reference_time: datetime,
) -> None:
    applications = InMemoryApplicationRepository()
    sync_states = InMemorySourceSyncStateRepository()
    first_user = uuid4()
    second_user = uuid4()
    opportunity_id = uuid4()
    first_application = _application(first_user, opportunity_id, reference_time)
    second_application = _application(second_user, opportunity_id, reference_time)

    applications.save(first_application)
    applications.save(second_application)
    altered_transition = first_application.transitions[0].model_copy(
        update={"reason": "Tentativa ficticia de reescrever o historico."}
    )
    tampered_application = first_application.model_copy(
        update={"transitions": (altered_transition,)}
    )
    with pytest.raises(ValueError, match="transition history is append-only"):
        applications.save(tampered_application)
    sync_states.save(
        SourceSyncState(
            source_id="public-source",
            last_attempt_at=reference_time,
            last_remote_success_at=reference_time,
            last_data_change_at=reference_time,
            cursor="page-2",
        )
    )

    assert applications.get(second_user, first_application.application_id) is None
    assert applications.list_for_user(first_user) == [first_application]
    state = sync_states.get("public-source")
    assert state is not None
    assert state.cursor == "page-2"
