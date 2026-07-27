"""Deterministic matching mappings and transactional use cases."""

from __future__ import annotations

from datetime import datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AwareDatetime, ConfigDict

from job_hunter.application.matching_errors import (
    MatchingConflictError,
    MatchingNotFoundError,
    MatchingReferenceError,
)
from job_hunter.application.matching_projection import (
    project_candidate_profile,
    project_job_posting,
)
from job_hunter.application.matching_uow import MatchingUnitOfWorkFactory
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import (
    JobCatalogRepository,
    ScoringPolicyVersionRepository,
    UserJobMatchRepository,
)
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingObservation,
)
from job_hunter.domain.enums import (
    ConfidenceLevel,
    MatchAnalysisStatus,
    MatchRecommendation,
    PriorityLevel,
    Recommendation,
)
from job_hunter.domain.matching import (
    MatchEvaluation,
    MatchEvaluationEvidence,
    MatchEvaluationInput,
    MatchScoreComponent,
    MatchScoreReason,
    ScoringPolicyVersion,
    UserJobMatch,
)
from job_hunter.domain.models import DomainModel, ScoreEvaluation
from job_hunter.domain.profile import (
    PreferenceVersion,
    ProfileSnapshot,
    ResumeVersion,
)
from job_hunter.scoring.scorer import DeterministicScorer

ALGORITHM_VERSION = "deterministic-scorer-1"

_RECOMMENDATIONS = {
    Recommendation.HIGH_PRIORITY: MatchRecommendation.RECOMMENDED,
    Recommendation.APPLY: MatchRecommendation.RECOMMENDED,
    Recommendation.REVIEW: MatchRecommendation.REVIEW_REQUIRED,
    Recommendation.LOW_PRIORITY: MatchRecommendation.LOW_PRIORITY,
    Recommendation.CLOSED: MatchRecommendation.NOT_RECOMMENDED,
}

_PRIORITIES = {
    Recommendation.HIGH_PRIORITY: PriorityLevel.VERY_HIGH,
    Recommendation.APPLY: PriorityLevel.HIGH,
    Recommendation.REVIEW: PriorityLevel.MEDIUM,
    Recommendation.LOW_PRIORITY: PriorityLevel.LOW,
    Recommendation.CLOSED: PriorityLevel.VERY_LOW,
}


class ImmutableMatchingCommand(DomainModel):
    model_config = ConfigDict(frozen=True)


class EvaluateOpportunityCommand(ImmutableMatchingCommand):
    evaluation_request_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    evaluated_at: AwareDatetime
    rules: BusinessRules


class EvaluateOpportunityResult(ImmutableMatchingCommand):
    evaluation: MatchEvaluation
    match: UserJobMatch
    created: bool


def build_scoring_policy_version(
    rules: BusinessRules,
    *,
    created_at: datetime,
) -> ScoringPolicyVersion:
    """Freeze the validated rules exactly once for persistent evaluation references."""

    return ScoringPolicyVersion.from_payload(
        rules.model_dump(mode="json"),
        created_at=created_at,
    )


def build_match_evaluation(
    score: ScoreEvaluation,
    *,
    evaluation_request_id: UUID,
    match_id: UUID,
    user_id: UUID,
    opportunity: Opportunity,
    resume: ResumeVersion,
    preferences: PreferenceVersion,
    observations: tuple[SourcePostingObservation, ...],
    scoring_policy: ScoringPolicyVersion,
    algorithm_version: str = ALGORITHM_VERSION,
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN,
    confidence_reasons: tuple[str, ...] = (
        "A confianca da heuristica ainda nao foi calibrada com resultados reais.",
    ),
) -> MatchEvaluation:
    """Create an auditable result without importing infrastructure into the scorer."""

    _validate_canonical_references(
        score=score,
        user_id=user_id,
        opportunity=opportunity,
        resume=resume,
        preferences=preferences,
        observations=observations,
        scoring_policy=scoring_policy,
    )
    evidence = tuple(
        MatchEvaluationEvidence(
            source_posting_id=observation.source_posting_id,
            source_posting_observation_id=observation.observation_id,
            payload_sha256=observation.payload_sha256,
        )
        for observation in observations
    )
    matching_input = MatchEvaluationInput.create(
        user_id=user_id,
        opportunity_id=opportunity.opportunity_id,
        opportunity_scope=opportunity.scope,
        resume_version_id=resume.resume_version_id,
        preference_version_id=preferences.preference_version_id,
        scoring_policy_version_id=scoring_policy.scoring_policy_version_id,
        algorithm_version=algorithm_version,
        reference_time=score.evaluated_at,
        evidence=evidence,
    )
    recommendation = _RECOMMENDATIONS[score.recommendation]
    return MatchEvaluation(
        evaluation_request_id=evaluation_request_id,
        match_id=match_id,
        user_id=user_id,
        opportunity_id=opportunity.opportunity_id,
        opportunity_scope=opportunity.scope,
        matching_input=matching_input,
        evaluated_at=score.evaluated_at,
        overall_score=score.priority_score,
        score_components=(
            MatchScoreComponent(
                component_id="direct_fit",
                score=score.direct_fit_score,
            ),
            MatchScoreComponent(
                component_id="transferability",
                score=score.transferability_score,
            ),
            MatchScoreComponent(
                component_id="location",
                score=score.location_score,
            ),
            MatchScoreComponent(
                component_id="freshness",
                score=score.freshness_score,
            ),
        ),
        interview_potential_heuristic=score.interview_potential_heuristic,
        priority=_PRIORITIES[score.recommendation],
        recommendation=recommendation,
        summary=(
            f"Avaliacao deterministica concluida com prioridade {score.priority_score:.2f}/100."
        ),
        score_reasons=tuple(
            MatchScoreReason(
                rule_id=reason.rule_id,
                category=reason.category,
                impact=reason.impact,
                explanation=reason.explanation,
                evidence=tuple(reason.evidence),
            )
            for reason in score.reasons
        ),
        strengths=tuple(score.direct_matches),
        transferable_skills=tuple(score.transferable_skills),
        gaps=tuple(score.technical_gaps),
        risks=tuple(score.risks),
        confidence=confidence,
        confidence_reasons=confidence_reasons,
        human_review_required=score.human_review_required,
        review_reasons=tuple(score.review_reasons),
        recommended_despite_stack_difference=score.recommended_despite_stack_difference,
    )


def _validate_canonical_references(
    *,
    score: ScoreEvaluation,
    user_id: UUID,
    opportunity: Opportunity,
    resume: ResumeVersion,
    preferences: PreferenceVersion,
    observations: tuple[SourcePostingObservation, ...],
    scoring_policy: ScoringPolicyVersion,
) -> None:
    if resume.user_id != user_id or preferences.user_id != user_id:
        raise ValueError("matching profile versions must belong to the evaluated user")
    if opportunity.scope.owner_user_id not in {None, user_id}:
        raise ValueError("matching cannot use another user's private opportunity")
    if not observations:
        raise ValueError("matching requires at least one source observation")
    opportunity_postings = set(opportunity.source_posting_ids)
    if any(item.source_posting_id not in opportunity_postings for item in observations):
        raise ValueError("matching evidence must belong to the evaluated opportunity")
    if (
        score.rules_policy_id != scoring_policy.policy_id
        or score.rules_revision != scoring_policy.revision
    ):
        raise ValueError("score rules do not match the referenced scoring policy")


class MatchingService:
    """Evaluate one accessible opportunity and persist its full audit trail atomically."""

    def __init__(
        self,
        unit_of_work_factory: MatchingUnitOfWorkFactory,
        *,
        scorer: DeterministicScorer | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._scorer = scorer or DeterministicScorer()

    def evaluate_opportunity(
        self,
        command: EvaluateOpportunityCommand,
    ) -> EvaluateOpportunityResult:
        self._validate_scope(command)
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.matches.lock_identity(command.user_id, command.opportunity_id)
            existing_evaluation = unit_of_work.matches.get_evaluation_by_request(
                command.user_id,
                command.evaluation_request_id,
            )
            if existing_evaluation is not None:
                return self._existing_result(unit_of_work.matches, command, existing_evaluation)

            profile = self._load_profile(unit_of_work.profiles, command.user_id)
            opportunity, observations, postings = self._load_opportunity(
                unit_of_work.catalog,
                command,
            )
            candidate_projection = project_candidate_profile(profile)
            job_projection = project_job_posting(opportunity, postings, observations)
            score = self._scorer.score(
                job_projection,
                candidate_projection,
                command.rules,
                evaluated_at=command.evaluated_at,
            )
            scoring_policy = build_scoring_policy_version(
                command.rules,
                created_at=command.evaluated_at,
            )
            scoring_policy = self._save_policy(unit_of_work.policies, scoring_policy)

            match = unit_of_work.matches.get_match(command.user_id, command.opportunity_id)
            if match is None:
                match = UserJobMatch(
                    match_id=_match_id(command.user_id, command.opportunity_id),
                    user_id=command.user_id,
                    opportunity_id=command.opportunity_id,
                    opportunity_scope=command.opportunity_scope,
                    created_at=command.evaluated_at,
                    updated_at=command.evaluated_at,
                )
                unit_of_work.matches.save_match(match)
            elif match.opportunity_scope != command.opportunity_scope:
                raise MatchingConflictError("match opportunity scope cannot be changed")
            elif command.evaluated_at < match.updated_at:
                raise MatchingConflictError(
                    "matching evaluation cannot precede current match state"
                )

            evaluation = build_match_evaluation(
                score,
                evaluation_request_id=command.evaluation_request_id,
                match_id=match.match_id,
                user_id=command.user_id,
                opportunity=opportunity,
                resume=profile.resume,
                preferences=profile.preferences,
                observations=tuple(observations),
                scoring_policy=scoring_policy,
            )
            unit_of_work.matches.save_evaluation(evaluation)
            completed_match = match.model_copy(
                update={
                    "analysis_status": MatchAnalysisStatus.COMPLETED,
                    "recommendation": evaluation.recommendation,
                    "current_evaluation_id": evaluation.evaluation_id,
                    "updated_at": command.evaluated_at,
                }
            )
            unit_of_work.matches.save_match(completed_match)
            unit_of_work.commit()
            return EvaluateOpportunityResult(
                evaluation=evaluation,
                match=completed_match,
                created=True,
            )

    @staticmethod
    def _validate_scope(command: EvaluateOpportunityCommand) -> None:
        owner = command.opportunity_scope.owner_user_id
        if owner is not None and owner != command.user_id:
            raise MatchingReferenceError(
                "matching cannot access another user's private opportunity"
            )

    @staticmethod
    def _load_profile(repository: ProfileRepository, user_id: UUID) -> ProfileSnapshot:
        user = repository.get_user(user_id)
        if user is None:
            raise MatchingNotFoundError("matching user was not found")
        if user.active_resume_version_id is None or user.active_preference_version_id is None:
            raise MatchingReferenceError("matching requires a complete active profile")
        resume = repository.get_resume_version(user_id, user.active_resume_version_id)
        preferences = repository.get_preference_version(
            user_id,
            user.active_preference_version_id,
        )
        if resume is None or preferences is None:
            raise MatchingReferenceError("active profile versions are missing")
        return ProfileSnapshot(user=user, resume=resume, preferences=preferences)

    @staticmethod
    def _load_opportunity(
        repository: JobCatalogRepository,
        command: EvaluateOpportunityCommand,
    ) -> tuple[Opportunity, list[SourcePostingObservation], list[SourcePosting]]:
        opportunity = repository.get_opportunity(
            command.opportunity_scope,
            command.opportunity_id,
        )
        if opportunity is None:
            raise MatchingNotFoundError("matching opportunity was not found")
        postings = []
        observations = []
        for posting_id in opportunity.source_posting_ids:
            posting = repository.get_posting(command.opportunity_scope, posting_id)
            if posting is None:
                raise MatchingReferenceError("opportunity source posting is missing")
            observation = repository.get_observation(
                command.opportunity_scope,
                posting.current_observation_id,
            )
            if observation is None:
                raise MatchingReferenceError("current source posting observation is missing")
            postings.append(posting)
            observations.append(observation)
        return opportunity, observations, postings

    @staticmethod
    def _save_policy(
        repository: ScoringPolicyVersionRepository,
        policy: ScoringPolicyVersion,
    ) -> ScoringPolicyVersion:
        existing = repository.get_by_identity(policy.policy_id, policy.revision)
        if existing is not None:
            existing_payload = existing.model_dump(exclude={"created_at"})
            new_payload = policy.model_dump(exclude={"created_at"})
            if existing_payload != new_payload:
                raise MatchingConflictError(
                    "scoring policy identifier cannot reference different rules"
                )
            return existing
        existing_by_id = repository.get(policy.scoring_policy_version_id)
        if existing_by_id is not None:
            raise MatchingConflictError(
                "scoring policy identifier cannot reference different rules"
            )
        repository.save(policy)
        return policy

    @staticmethod
    def _existing_result(
        repository: UserJobMatchRepository,
        command: EvaluateOpportunityCommand,
        evaluation: MatchEvaluation,
    ) -> EvaluateOpportunityResult:
        if (
            evaluation.opportunity_id != command.opportunity_id
            or evaluation.opportunity_scope != command.opportunity_scope
        ):
            raise MatchingConflictError(
                "evaluation request identifier was already used for another opportunity"
            )
        match = repository.get_match(command.user_id, command.opportunity_id)
        if match is None or match.current_evaluation_id is None:
            raise MatchingReferenceError("idempotent evaluation has no current match state")
        return EvaluateOpportunityResult(
            evaluation=evaluation,
            match=match,
            created=False,
        )


def _match_id(user_id: UUID, opportunity_id: UUID) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"job-hunter:match:{user_id}:{opportunity_id}",
    )
