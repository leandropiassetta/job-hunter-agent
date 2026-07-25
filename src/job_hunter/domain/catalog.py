"""Shared job-catalog domain models for SaaS-ready in-memory validation."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import AnyHttpUrl, AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    JobAvailability,
    Seniority,
    WorkMode,
)
from job_hunter.domain.models import (
    CountryCode,
    DomainModel,
    NonEmptyString,
    SalaryReference,
)


class ImmutableDomainModel(DomainModel):
    """Base for append-only facts that must not be changed after creation."""

    model_config = ConfigDict(frozen=True)


def _unique_uuids(values: tuple[UUID, ...]) -> tuple[UUID, ...]:
    if len(values) != len(set(values)):
        raise ValueError("identifiers must be unique")
    return values


def _unique_text(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip()
        folded = value.casefold()
        if value and folded not in seen:
            seen.add(folded)
            result.append(value)
    return tuple(result)


class SourcePostingObservation(ImmutableDomainModel):
    """Immutable version of the data observed for one source publication."""

    observation_id: UUID = Field(default_factory=uuid4)
    source_posting_id: UUID
    observed_at: AwareDatetime
    source_published_at: AwareDatetime | None = None
    original_url: AnyHttpUrl
    content_hash: NonEmptyString
    connector_version: NonEmptyString
    schema_version: NonEmptyString
    availability: JobAvailability = JobAvailability.UNKNOWN
    title: NonEmptyString
    company: NonEmptyString
    country_code: CountryCode | None = None
    city: str | None = None
    region: str | None = None
    work_mode: WorkMode = WorkMode.UNKNOWN
    contract_type: ContractType = ContractType.UNKNOWN
    seniority: Seniority = Seniority.UNKNOWN
    job_language: str | None = None
    description: NonEmptyString
    requirements: tuple[str, ...] = ()
    salary_references: tuple[SalaryReference, ...] = ()

    @field_validator("requirements")
    @classmethod
    def normalize_requirements(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique_text(values)

    @model_validator(mode="after")
    def original_url_has_no_credentials(self) -> SourcePostingObservation:
        if self.original_url.username is not None or self.original_url.password is not None:
            raise ValueError("source posting URLs cannot contain credentials")
        return self


class SourcePosting(DomainModel):
    """Current source-specific projection without discarding observation history."""

    source_posting_id: UUID = Field(default_factory=uuid4)
    source_id: NonEmptyString
    original_id: NonEmptyString
    original_url: AnyHttpUrl
    first_discovered_at: AwareDatetime
    last_synchronized_at: AwareDatetime
    last_confirmed_open_at: AwareDatetime | None = None
    availability: JobAvailability = JobAvailability.UNKNOWN
    current_observation_id: UUID
    observation_ids: tuple[UUID, ...] = Field(min_length=1)

    @field_validator("observation_ids")
    @classmethod
    def unique_observation_ids(cls, values: tuple[UUID, ...]) -> tuple[UUID, ...]:
        return _unique_uuids(values)

    @model_validator(mode="after")
    def valid_projection(self) -> SourcePosting:
        if self.current_observation_id not in self.observation_ids:
            raise ValueError("current observation must belong to the source posting")
        if self.last_synchronized_at < self.first_discovered_at:
            raise ValueError("last synchronization cannot precede first discovery")
        if self.last_confirmed_open_at is not None:
            if self.last_confirmed_open_at < self.first_discovered_at:
                raise ValueError("open confirmation cannot precede first discovery")
            if self.last_confirmed_open_at > self.last_synchronized_at:
                raise ValueError("open confirmation cannot be after last synchronization")
        if self.original_url.username is not None or self.original_url.password is not None:
            raise ValueError("source posting URLs cannot contain credentials")
        return self

    def identity_key(self) -> tuple[str, str]:
        return self.source_id, self.original_id


class Opportunity(DomainModel):
    """Non-destructive group of source postings that may represent one opening."""

    opportunity_id: UUID = Field(default_factory=uuid4)
    source_posting_ids: tuple[UUID, ...] = Field(min_length=1)
    created_at: AwareDatetime
    updated_at: AwareDatetime
    deduplication_confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    deduplication_reasons: tuple[NonEmptyString, ...] = Field(min_length=1)
    human_review_required: bool = True

    @field_validator("source_posting_ids")
    @classmethod
    def unique_source_posting_ids(cls, values: tuple[UUID, ...]) -> tuple[UUID, ...]:
        return _unique_uuids(values)

    @model_validator(mode="after")
    def valid_period(self) -> Opportunity:
        if self.updated_at < self.created_at:
            raise ValueError("opportunity update cannot precede creation")
        return self


class SourceSyncState(DomainModel):
    """Durable synchronization checkpoint; this is operational state, not cache."""

    source_id: NonEmptyString
    last_attempt_at: AwareDatetime | None = None
    last_remote_success_at: AwareDatetime | None = None
    last_data_change_at: AwareDatetime | None = None
    next_allowed_at: AwareDatetime | None = None
    cursor: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    consecutive_failures: int = Field(default=0, ge=0)
    last_error_code: str | None = None

    @model_validator(mode="after")
    def valid_timeline(self) -> SourceSyncState:
        if self.last_remote_success_at is not None:
            if self.last_attempt_at is None:
                raise ValueError("remote success requires a recorded attempt")
            if self.last_remote_success_at > self.last_attempt_at:
                raise ValueError("remote success cannot be after the latest attempt")
        if self.last_data_change_at is not None:
            if self.last_remote_success_at is None:
                raise ValueError("data change requires a remote success")
            if self.last_data_change_at > self.last_remote_success_at:
                raise ValueError("data change cannot be after remote success")
        return self
