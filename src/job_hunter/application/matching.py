"""Pure mappings between canonical records and deterministic scorer projections."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import Opportunity, SourcePostingObservation
from job_hunter.domain.enums import (
    ConfidenceLevel,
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
)
from job_hunter.domain.models import ScoreEvaluation
from job_hunter.domain.profile import PreferenceVersion, ResumeVersion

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
