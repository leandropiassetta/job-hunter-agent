"""Invariants for canonical, reproducible matching records."""

from datetime import datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import (
    ConfidenceLevel,
    MatchRecommendation,
    PriorityLevel,
    RuleCategory,
)
from job_hunter.domain.matching import (
    MatchEvaluation,
    MatchEvaluationEvidence,
    MatchEvaluationInput,
    MatchScoreComponent,
    MatchScoreReason,
    ScoringPolicyVersion,
)


def _evidence() -> MatchEvaluationEvidence:
    return MatchEvaluationEvidence(
        source_posting_id=uuid4(),
        source_posting_observation_id=uuid4(),
        payload_sha256="a" * 64,
    )


def _matching_input(reference_time: datetime) -> MatchEvaluationInput:
    return MatchEvaluationInput.create(
        user_id=uuid4(),
        opportunity_id=uuid4(),
        opportunity_scope=CatalogScope.shared(),
        resume_version_id=uuid4(),
        preference_version_id=uuid4(),
        scoring_policy_version_id=uuid4(),
        algorithm_version="deterministic-test-1",
        reference_time=reference_time,
        evidence=(_evidence(),),
    )


def test_scoring_policy_snapshot_is_canonical_and_content_addressed(
    reference_time: datetime,
) -> None:
    payload = {
        "schema_version": 1,
        "policy_id": "fictional-policy",
        "revision": 1,
        "effective_from": "2026-01-01",
        "scoring": {"maximum": 100, "minimum": 0},
    }

    first = ScoringPolicyVersion.from_payload(payload, created_at=reference_time)
    reordered = ScoringPolicyVersion.from_payload(
        dict(reversed(tuple(payload.items()))),
        created_at=reference_time,
    )

    assert first.scoring_policy_version_id == reordered.scoring_policy_version_id
    assert first.rules_sha256 == reordered.rules_sha256
    assert first.canonical_rules_json == reordered.canonical_rules_json

    tampered = first.model_dump(mode="python")
    tampered["rules_sha256"] = "b" * 64
    with pytest.raises(ValidationError, match="hash does not match"):
        ScoringPolicyVersion.model_validate(tampered)


def test_matching_input_is_order_independent_and_rejects_duplicate_postings(
    reference_time: datetime,
) -> None:
    first = _evidence()
    second = _evidence()
    resume_version_id = uuid4()
    preference_version_id = uuid4()
    scoring_policy_version_id = uuid4()
    user_id = uuid4()
    opportunity_id = uuid4()

    def create_input(
        evidence: tuple[MatchEvaluationEvidence, ...],
    ) -> MatchEvaluationInput:
        return MatchEvaluationInput.create(
            user_id=user_id,
            opportunity_id=opportunity_id,
            opportunity_scope=CatalogScope.shared(),
            resume_version_id=resume_version_id,
            preference_version_id=preference_version_id,
            scoring_policy_version_id=scoring_policy_version_id,
            algorithm_version="deterministic-test-1",
            reference_time=reference_time,
            evidence=evidence,
        )

    ordered = create_input((first, second))
    reversed_input = create_input((second, first))
    other_opportunity = MatchEvaluationInput.create(
        user_id=user_id,
        opportunity_id=uuid4(),
        opportunity_scope=CatalogScope.shared(),
        resume_version_id=resume_version_id,
        preference_version_id=preference_version_id,
        scoring_policy_version_id=scoring_policy_version_id,
        algorithm_version="deterministic-test-1",
        reference_time=reference_time,
        evidence=(first, second),
    )

    assert ordered.evidence == reversed_input.evidence
    assert ordered.input_sha256 == reversed_input.input_sha256
    assert ordered.input_sha256 != other_opportunity.input_sha256

    duplicate_posting = second.model_copy(update={"source_posting_id": first.source_posting_id})
    with pytest.raises(ValidationError, match="one observation per source posting"):
        create_input((first, duplicate_posting))


def test_match_evaluation_rejects_another_users_private_opportunity(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="another user's private opportunity"):
        MatchEvaluation(
            evaluation_request_id=uuid4(),
            match_id=uuid4(),
            user_id=uuid4(),
            opportunity_id=uuid4(),
            opportunity_scope=CatalogScope.private(uuid4()),
            matching_input=_matching_input(reference_time),
            evaluated_at=reference_time,
            overall_score=80,
            score_components=(MatchScoreComponent(component_id="direct_fit", score=80),),
            interview_potential_heuristic=70,
            priority=PriorityLevel.HIGH,
            recommendation=MatchRecommendation.RECOMMENDED,
            summary="Avaliacao inteiramente ficticia.",
            score_reasons=(
                MatchScoreReason(
                    rule_id="fictional-rule",
                    category=RuleCategory.DIRECT_FIT,
                    impact=10,
                    explanation="Regra inteiramente ficticia.",
                ),
            ),
            confidence=ConfidenceLevel.UNKNOWN,
            confidence_reasons=("A confianca ficticia ainda nao foi calibrada.",),
        )


def test_matching_input_hash_cannot_be_reused_with_different_references(
    reference_time: datetime,
) -> None:
    matching_input = _matching_input(reference_time)
    tampered = matching_input.model_dump(mode="python")
    tampered["resume_version_id"] = uuid4()

    with pytest.raises(ValidationError, match="hash does not match"):
        MatchEvaluationInput.model_validate(tampered)
