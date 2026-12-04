"""Canonical, tenant-owned matching records and reproducible inputs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import date
from enum import StrEnum
from typing import Any, Self
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import (
    ConfidenceLevel,
    MatchAnalysisStatus,
    MatchRecommendation,
    PriorityLevel,
    RuleCategory,
)
from job_hunter.domain.models import DomainModel, NonEmptyString


class ImmutableMatchRecord(DomainModel):
    model_config = ConfigDict(frozen=True)


def _normalized_items(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip()
        folded = value.casefold()
        if value and folded not in seen:
            seen.add(folded)
            result.append(value)
    return tuple(result)


def _canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(
        payload,
        allow_nan=False,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )


class ScoringPolicyVersion(ImmutableMatchRecord):
    """Immutable rules snapshot referenced by any persistent evaluation."""

    scoring_policy_version_id: UUID
    policy_id: NonEmptyString
    revision: int = Field(ge=1)
    schema_version: int = Field(ge=1)
    effective_from: date
    canonical_rules_json: NonEmptyString
    rules_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    created_at: AwareDatetime

    @classmethod
    def from_payload(
        cls,
        payload: Mapping[str, Any],
        *,
        created_at: AwareDatetime,
    ) -> ScoringPolicyVersion:
        canonical_payload = _canonical_json(payload)
        rules_sha256 = hashlib.sha256(canonical_payload.encode()).hexdigest()
        policy_id = str(payload.get("policy_id", ""))
        revision = payload.get("revision")
        schema_version = payload.get("schema_version")
        effective_from = payload.get("effective_from")
        return cls.model_validate(
            {
                "scoring_policy_version_id": uuid5(
                    NAMESPACE_URL,
                    f"job-hunter:scoring-policy:{policy_id}:{revision}:{rules_sha256}",
                ),
                "policy_id": policy_id,
                "revision": revision,
                "schema_version": schema_version,
                "effective_from": effective_from,
                "canonical_rules_json": canonical_payload,
                "rules_sha256": rules_sha256,
                "created_at": created_at,
            }
        )

    @model_validator(mode="after")
    def payload_matches_identity_and_hash(self) -> Self:
        try:
            payload = json.loads(self.canonical_rules_json)
        except json.JSONDecodeError as error:
            raise ValueError("scoring policy payload must be valid JSON") from error
        if not isinstance(payload, dict):
            raise ValueError("scoring policy payload must be a JSON object")
        if _canonical_json(payload) != self.canonical_rules_json:
            raise ValueError("scoring policy payload must use canonical JSON")
        actual_hash = hashlib.sha256(self.canonical_rules_json.encode()).hexdigest()
        if actual_hash != self.rules_sha256:
            raise ValueError("scoring policy hash does not match its payload")
        expected_identity = (
            payload.get("policy_id"),
            payload.get("revision"),
            payload.get("schema_version"),
            payload.get("effective_from"),
        )
        actual_identity = (
            self.policy_id,
            self.revision,
            self.schema_version,
            self.effective_from.isoformat(),
        )
        if expected_identity != actual_identity:
            raise ValueError("scoring policy identity does not match its payload")
        return self


class MatchEvaluationEvidence(ImmutableMatchRecord):
    """Exact immutable source observation used by one evaluation."""

    source_posting_id: UUID
    source_posting_observation_id: UUID
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class MatchInvalidationCause(StrEnum):
    RESUME_VERSION_CHANGED = "resume_version_changed"
    PREFERENCE_VERSION_CHANGED = "preference_version_changed"
    OPPORTUNITY_EVIDENCE_CHANGED = "opportunity_evidence_changed"
    SCORING_POLICY_CHANGED = "scoring_policy_changed"
    ALGORITHM_CHANGED = "algorithm_changed"
    FRESHNESS_BAND_CHANGED = "freshness_band_changed"
    # ADR-0027: the opportunity has never been evaluated for this user.
    NOT_EVALUATED = "not_evaluated"


class MatchDependencySnapshot(ImmutableMatchRecord):
    """Canonical dependencies that can make an existing evaluation stale."""

    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    resume_version_id: UUID
    preference_version_id: UUID
    scoring_policy_version_id: UUID
    algorithm_version: NonEmptyString
    freshness_rule_id: NonEmptyString
    evidence: tuple[MatchEvaluationEvidence, ...] = Field(min_length=1)
    dependency_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @classmethod
    def create(
        cls,
        *,
        user_id: UUID,
        opportunity_id: UUID,
        opportunity_scope: CatalogScope,
        resume_version_id: UUID,
        preference_version_id: UUID,
        scoring_policy_version_id: UUID,
        algorithm_version: str,
        freshness_rule_id: str,
        evidence: tuple[MatchEvaluationEvidence, ...],
    ) -> MatchDependencySnapshot:
        ordered_evidence = tuple(
            sorted(
                evidence,
                key=lambda item: (
                    str(item.source_posting_id),
                    str(item.source_posting_observation_id),
                ),
            )
        )
        payload = cls._fingerprint_payload(
            user_id=user_id,
            opportunity_id=opportunity_id,
            opportunity_scope=opportunity_scope,
            resume_version_id=resume_version_id,
            preference_version_id=preference_version_id,
            scoring_policy_version_id=scoring_policy_version_id,
            algorithm_version=algorithm_version,
            freshness_rule_id=freshness_rule_id,
            evidence=ordered_evidence,
        )
        return cls(
            user_id=user_id,
            opportunity_id=opportunity_id,
            opportunity_scope=opportunity_scope,
            resume_version_id=resume_version_id,
            preference_version_id=preference_version_id,
            scoring_policy_version_id=scoring_policy_version_id,
            algorithm_version=algorithm_version,
            freshness_rule_id=freshness_rule_id,
            evidence=ordered_evidence,
            dependency_sha256=hashlib.sha256(_canonical_json(payload).encode()).hexdigest(),
        )

    @field_validator("evidence")
    @classmethod
    def evidence_is_unique(
        cls,
        values: tuple[MatchEvaluationEvidence, ...],
    ) -> tuple[MatchEvaluationEvidence, ...]:
        posting_ids = [item.source_posting_id for item in values]
        observation_ids = [item.source_posting_observation_id for item in values]
        if len(posting_ids) != len(set(posting_ids)):
            raise ValueError("matching dependencies accept one observation per source posting")
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("matching dependency observations must be unique")
        return tuple(
            sorted(
                values,
                key=lambda item: (
                    str(item.source_posting_id),
                    str(item.source_posting_observation_id),
                ),
            )
        )

    @model_validator(mode="after")
    def hash_matches_dependencies(self) -> Self:
        if (
            self.opportunity_scope.owner_user_id is not None
            and self.opportunity_scope.owner_user_id != self.user_id
        ):
            raise ValueError("matching dependencies cannot use another user's opportunity")
        payload = self._fingerprint_payload(
            user_id=self.user_id,
            opportunity_id=self.opportunity_id,
            opportunity_scope=self.opportunity_scope,
            resume_version_id=self.resume_version_id,
            preference_version_id=self.preference_version_id,
            scoring_policy_version_id=self.scoring_policy_version_id,
            algorithm_version=self.algorithm_version,
            freshness_rule_id=self.freshness_rule_id,
            evidence=self.evidence,
        )
        actual_hash = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
        if actual_hash != self.dependency_sha256:
            raise ValueError("matching dependency hash does not match its references")
        return self

    @staticmethod
    def _fingerprint_payload(
        *,
        user_id: UUID,
        opportunity_id: UUID,
        opportunity_scope: CatalogScope,
        resume_version_id: UUID,
        preference_version_id: UUID,
        scoring_policy_version_id: UUID,
        algorithm_version: str,
        freshness_rule_id: str,
        evidence: tuple[MatchEvaluationEvidence, ...],
    ) -> dict[str, Any]:
        return {
            "algorithm_version": algorithm_version,
            "evidence": [item.model_dump(mode="json") for item in evidence],
            "freshness_rule_id": freshness_rule_id,
            "opportunity_id": str(opportunity_id),
            "opportunity_scope": opportunity_scope.model_dump(mode="json"),
            "preference_version_id": str(preference_version_id),
            "resume_version_id": str(resume_version_id),
            "scoring_policy_version_id": str(scoring_policy_version_id),
            "user_id": str(user_id),
        }


class MatchEvaluationInput(ImmutableMatchRecord):
    """References and reference time that make a score reproducible."""

    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    resume_version_id: UUID
    preference_version_id: UUID
    scoring_policy_version_id: UUID
    algorithm_version: NonEmptyString
    freshness_rule_id: NonEmptyString | None = None
    reference_time: AwareDatetime
    evidence: tuple[MatchEvaluationEvidence, ...] = Field(min_length=1)
    input_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @classmethod
    def create(
        cls,
        *,
        user_id: UUID,
        opportunity_id: UUID,
        opportunity_scope: CatalogScope,
        resume_version_id: UUID,
        preference_version_id: UUID,
        scoring_policy_version_id: UUID,
        algorithm_version: str,
        reference_time: AwareDatetime,
        evidence: tuple[MatchEvaluationEvidence, ...],
        freshness_rule_id: str | None = None,
    ) -> MatchEvaluationInput:
        ordered_evidence = tuple(
            sorted(
                evidence,
                key=lambda item: (
                    str(item.source_posting_id),
                    str(item.source_posting_observation_id),
                ),
            )
        )
        payload = cls._fingerprint_payload(
            user_id=user_id,
            opportunity_id=opportunity_id,
            opportunity_scope=opportunity_scope,
            resume_version_id=resume_version_id,
            preference_version_id=preference_version_id,
            scoring_policy_version_id=scoring_policy_version_id,
            algorithm_version=algorithm_version,
            freshness_rule_id=freshness_rule_id,
            reference_time=reference_time,
            evidence=ordered_evidence,
        )
        input_sha256 = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
        return cls(
            user_id=user_id,
            opportunity_id=opportunity_id,
            opportunity_scope=opportunity_scope,
            resume_version_id=resume_version_id,
            preference_version_id=preference_version_id,
            scoring_policy_version_id=scoring_policy_version_id,
            algorithm_version=algorithm_version,
            freshness_rule_id=freshness_rule_id,
            reference_time=reference_time,
            evidence=ordered_evidence,
            input_sha256=input_sha256,
        )

    @field_validator("evidence")
    @classmethod
    def evidence_is_unique_and_ordered(
        cls,
        values: tuple[MatchEvaluationEvidence, ...],
    ) -> tuple[MatchEvaluationEvidence, ...]:
        posting_ids = [item.source_posting_id for item in values]
        observation_ids = [item.source_posting_observation_id for item in values]
        if len(posting_ids) != len(set(posting_ids)):
            raise ValueError("a matching input accepts one observation per source posting")
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("matching evidence observations must be unique")
        return tuple(
            sorted(
                values,
                key=lambda item: (
                    str(item.source_posting_id),
                    str(item.source_posting_observation_id),
                ),
            )
        )

    @model_validator(mode="after")
    def input_hash_matches_references(self) -> Self:
        if (
            self.opportunity_scope.owner_user_id is not None
            and self.opportunity_scope.owner_user_id != self.user_id
        ):
            raise ValueError("matching input cannot reference another user's private opportunity")
        payload = self._fingerprint_payload(
            user_id=self.user_id,
            opportunity_id=self.opportunity_id,
            opportunity_scope=self.opportunity_scope,
            resume_version_id=self.resume_version_id,
            preference_version_id=self.preference_version_id,
            scoring_policy_version_id=self.scoring_policy_version_id,
            algorithm_version=self.algorithm_version,
            freshness_rule_id=self.freshness_rule_id,
            reference_time=self.reference_time,
            evidence=self.evidence,
        )
        actual_hash = hashlib.sha256(_canonical_json(payload).encode()).hexdigest()
        if actual_hash != self.input_sha256:
            raise ValueError("matching input hash does not match its references")
        return self

    @staticmethod
    def _fingerprint_payload(
        *,
        user_id: UUID,
        opportunity_id: UUID,
        opportunity_scope: CatalogScope,
        resume_version_id: UUID,
        preference_version_id: UUID,
        scoring_policy_version_id: UUID,
        algorithm_version: str,
        freshness_rule_id: str | None,
        reference_time: AwareDatetime,
        evidence: tuple[MatchEvaluationEvidence, ...],
    ) -> dict[str, Any]:
        payload = {
            "algorithm_version": algorithm_version,
            "evidence": [item.model_dump(mode="json") for item in evidence],
            "opportunity_id": str(opportunity_id),
            "opportunity_scope": opportunity_scope.model_dump(mode="json"),
            "preference_version_id": str(preference_version_id),
            "reference_time": reference_time.isoformat(),
            "resume_version_id": str(resume_version_id),
            "scoring_policy_version_id": str(scoring_policy_version_id),
            "user_id": str(user_id),
        }
        if freshness_rule_id is not None:
            payload["freshness_rule_id"] = freshness_rule_id
        return payload


class MatchScoreComponent(ImmutableMatchRecord):
    component_id: NonEmptyString
    score: float = Field(ge=0, le=100)


class MatchScoreReason(ImmutableMatchRecord):
    rule_id: NonEmptyString
    category: RuleCategory
    impact: float
    explanation: NonEmptyString
    evidence: tuple[str, ...] = ()

    @field_validator("evidence")
    @classmethod
    def normalize_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _normalized_items(values)


class MatchEvaluation(ImmutableMatchRecord):
    """Append-only canonical result produced from exact, versioned inputs."""

    evaluation_id: UUID = Field(default_factory=uuid4)
    evaluation_request_id: UUID
    match_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    matching_input: MatchEvaluationInput
    evaluated_at: AwareDatetime
    overall_score: float = Field(ge=0, le=100)
    score_components: tuple[MatchScoreComponent, ...] = Field(min_length=1)
    interview_potential_heuristic: float | None = Field(ge=0, le=100)
    priority: PriorityLevel
    recommendation: MatchRecommendation
    summary: NonEmptyString
    score_reasons: tuple[MatchScoreReason, ...] = Field(min_length=1)
    strengths: tuple[str, ...] = ()
    transferable_skills: tuple[str, ...] = ()
    gaps: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    critical_questions: tuple[str, ...] = ()
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    confidence_reasons: tuple[NonEmptyString, ...] = Field(min_length=1)
    human_review_required: bool = False
    review_reasons: tuple[str, ...] = ()
    recommended_despite_stack_difference: bool = False

    @field_validator(
        "strengths",
        "transferable_skills",
        "gaps",
        "risks",
        "critical_questions",
        "confidence_reasons",
        "review_reasons",
    )
    @classmethod
    def normalize_explanation_items(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _normalized_items(values)

    @model_validator(mode="after")
    def evaluation_has_consistent_access_and_result(self) -> Self:
        if (
            self.opportunity_scope.owner_user_id is not None
            and self.opportunity_scope.owner_user_id != self.user_id
        ):
            raise ValueError("a user cannot evaluate another user's private opportunity")
        if (
            self.matching_input.user_id != self.user_id
            or self.matching_input.opportunity_id != self.opportunity_id
            or self.matching_input.opportunity_scope != self.opportunity_scope
        ):
            raise ValueError("matching input context does not match its evaluation")
        if self.recommendation == MatchRecommendation.UNASSESSED:
            raise ValueError("a completed evaluation cannot be unassessed")
        if self.evaluated_at != self.matching_input.reference_time:
            raise ValueError("evaluation time must match the scoring reference time")
        component_ids = [item.component_id for item in self.score_components]
        if len(component_ids) != len(set(component_ids)):
            raise ValueError("matching score component identifiers must be unique")
        return self


class UserJobMatch(DomainModel):
    """Tenant-owned relationship with a private or shared accessible opportunity."""

    match_id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    analysis_status: MatchAnalysisStatus = MatchAnalysisStatus.PENDING
    recommendation: MatchRecommendation = MatchRecommendation.UNASSESSED
    current_evaluation_id: UUID | None = None
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def valid_current_evaluation_and_access(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("match update cannot precede creation")
        if (
            self.opportunity_scope.owner_user_id is not None
            and self.opportunity_scope.owner_user_id != self.user_id
        ):
            raise ValueError("a user cannot match another user's private opportunity")
        if self.current_evaluation_id is None:
            if self.recommendation != MatchRecommendation.UNASSESSED:
                raise ValueError("a recommendation requires a current evaluation")
        elif self.recommendation == MatchRecommendation.UNASSESSED:
            raise ValueError("a current evaluation requires a recommendation")
        if (
            self.analysis_status == MatchAnalysisStatus.COMPLETED
            and self.current_evaluation_id is None
        ):
            raise ValueError("completed matching requires a current evaluation")
        return self
