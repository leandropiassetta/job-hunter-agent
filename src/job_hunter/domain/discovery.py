"""Domain models for deterministic discovery of potential job sources."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import AnyHttpUrl, AwareDatetime, Field, field_validator, model_validator

from job_hunter.domain.enums import (
    ConfidenceLevel,
    DiscoveryDecisionType,
    DiscoveryEvidenceType,
    SourceAccessMethod,
    SourceLifecycleStatus,
)
from job_hunter.domain.models import ConfidenceAssessment, DomainModel, NonEmptyString


def _unique_nonempty(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip()
        folded = value.casefold()
        if value and folded not in seen:
            seen.add(folded)
            result.append(value)
    return result


class DiscoveryEvidence(DomainModel):
    evidence_id: UUID = Field(default_factory=uuid4)
    strategy_id: NonEmptyString
    evidence_type: DiscoveryEvidenceType
    source_name: NonEmptyString
    homepage_url: AnyHttpUrl
    evidence_url: AnyHttpUrl
    observed_at: AwareDatetime
    access_method_hint: SourceAccessMethod = SourceAccessMethod.UNKNOWN
    content_fingerprint: NonEmptyString | None = None
    connector_id_hint: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    confidence_level: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    notes: list[str] = Field(default_factory=list)

    @field_validator("capabilities", "notes")
    @classmethod
    def unique_text_values(cls, values: list[str]) -> list[str]:
        return _unique_nonempty(values)

    @model_validator(mode="after")
    def public_urls_cannot_contain_credentials(self) -> DiscoveryEvidence:
        for value in (self.homepage_url, self.evidence_url):
            if value.username is not None or value.password is not None:
                raise ValueError("discovery URLs cannot contain credentials")
        return self


class KnownSource(DomainModel):
    source_id: NonEmptyString
    display_name: NonEmptyString
    domains: list[NonEmptyString] = Field(min_length=1)
    connector_id: NonEmptyString
    access_method: NonEmptyString
    permission_status: NonEmptyString
    enabled: bool = False

    @field_validator("domains")
    @classmethod
    def unique_domains(cls, values: list[str]) -> list[str]:
        return _unique_nonempty(values)


class SourceCandidate(DomainModel):
    candidate_key: NonEmptyString
    canonical_name: NonEmptyString
    canonical_domain: NonEmptyString
    homepage_url: AnyHttpUrl
    first_discovered_at: AwareDatetime
    last_observed_at: AwareDatetime
    evidence_ids: list[UUID] = Field(min_length=1)
    strategy_ids: list[NonEmptyString] = Field(min_length=1)
    access_method_hints: list[SourceAccessMethod] = Field(min_length=1)
    connector_id_hints: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    confidence: ConfidenceAssessment
    status: SourceLifecycleStatus = SourceLifecycleStatus.DISCOVERED

    @field_validator("strategy_ids", "connector_id_hints", "capabilities")
    @classmethod
    def unique_text_values(cls, values: list[str]) -> list[str]:
        return _unique_nonempty(values)

    @field_validator("evidence_ids")
    @classmethod
    def unique_evidence_ids(cls, values: list[UUID]) -> list[UUID]:
        return list(dict.fromkeys(values))

    @field_validator("access_method_hints")
    @classmethod
    def unique_access_methods(cls, values: list[SourceAccessMethod]) -> list[SourceAccessMethod]:
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def valid_discovery_period(self) -> SourceCandidate:
        if self.last_observed_at < self.first_discovered_at:
            raise ValueError("last_observed_at cannot be before first_discovered_at")
        return self


class ConnectorProposal(DomainModel):
    proposal_id: UUID = Field(default_factory=uuid4)
    candidate_key: NonEmptyString
    status: SourceLifecycleStatus = SourceLifecycleStatus.PROPOSED
    created_at: AwareDatetime
    updated_at: AwareDatetime
    recommended_access_method: SourceAccessMethod
    recommended_connector_id: str | None = None
    reasons: list[NonEmptyString] = Field(min_length=1)
    risks: list[NonEmptyString] = Field(min_length=1)
    evidence_ids: list[UUID] = Field(min_length=1)
    confidence: ConfidenceAssessment
    human_review_required: bool = True
    automatically_approved: bool = False
    automatically_enabled: bool = False

    @field_validator("evidence_ids")
    @classmethod
    def unique_evidence_ids(cls, values: list[UUID]) -> list[UUID]:
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def automatic_activation_is_forbidden(self) -> ConnectorProposal:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")
        if self.automatically_approved or self.automatically_enabled:
            raise ValueError("discovered sources cannot be automatically approved or enabled")
        if not self.human_review_required:
            raise ValueError("connector proposals require human review")
        return self


class DiscoveryError(DomainModel):
    code: NonEmptyString
    message: NonEmptyString
    strategy_id: NonEmptyString


class DiscoveryBatch(DomainModel):
    strategy_id: NonEmptyString
    started_at: AwareDatetime
    completed_at: AwareDatetime
    evidence: list[DiscoveryEvidence] = Field(default_factory=list)
    errors: list[DiscoveryError] = Field(default_factory=list)

    @model_validator(mode="after")
    def valid_batch(self) -> DiscoveryBatch:
        if self.completed_at < self.started_at:
            raise ValueError("completed_at cannot be before started_at")
        if any(item.strategy_id != self.strategy_id for item in self.evidence):
            raise ValueError("all evidence must match the discovery strategy")
        if any(item.strategy_id != self.strategy_id for item in self.errors):
            raise ValueError("all errors must match the discovery strategy")
        return self


class DiscoveryDecision(DomainModel):
    decision_id: UUID = Field(default_factory=uuid4)
    decision_type: DiscoveryDecisionType
    decided_at: AwareDatetime
    rule_id: NonEmptyString
    rule_revision: int = Field(ge=1)
    reason: NonEmptyString
    confidence: ConfidenceLevel
    strategy_id: str | None = None
    evidence_ids: list[UUID] = Field(default_factory=list)
    candidate_key: str | None = None
    known_source_id: str | None = None
    human_review_required: bool = False

    @model_validator(mode="after")
    def decision_has_traceable_origin(self) -> DiscoveryDecision:
        if self.strategy_id is None and not self.evidence_ids:
            raise ValueError("discovery decisions require a strategy or evidence origin")
        return self


class DiscoveryRunResult(DomainModel):
    run_id: UUID = Field(default_factory=uuid4)
    started_at: AwareDatetime
    completed_at: AwareDatetime
    batches: list[DiscoveryBatch]
    evidence: list[DiscoveryEvidence]
    candidates: list[SourceCandidate]
    proposals: list[ConnectorProposal]
    decisions: list[DiscoveryDecision]

    @model_validator(mode="after")
    def valid_run_period(self) -> DiscoveryRunResult:
        if self.completed_at < self.started_at:
            raise ValueError("completed_at cannot be before started_at")
        return self
