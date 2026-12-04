"""Canonical job-catalog models with explicit tenant visibility."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, uuid4

from pydantic import (
    AnyHttpUrl,
    AwareDatetime,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from job_hunter.domain.enums import (
    CatalogVisibility,
    ConfidenceLevel,
    ContractType,
    JobAvailability,
    Seniority,
    SourceAccessMethod,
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


def _validate_public_url(value: AnyHttpUrl | None) -> None:
    if value is None:
        return
    if value.username is not None or value.password is not None:
        raise ValueError("source posting URLs cannot contain credentials")
    sensitive_query_keys = {
        "access_token",
        "api_key",
        "auth_token",
        "password",
        "signature",
        "token",
        "x-amz-signature",
    }
    query_keys = {
        key.casefold().replace("-", "_")
        for key, _ in parse_qsl(urlsplit(str(value)).query, keep_blank_values=True)
    }
    if query_keys & sensitive_query_keys:
        raise ValueError("source posting URLs cannot contain authentication parameters")


class CatalogScope(ImmutableDomainModel):
    """Security boundary for shared and tenant-owned catalog records."""

    visibility: CatalogVisibility
    owner_user_id: UUID | None = None

    @model_validator(mode="after")
    def ownership_matches_visibility(self) -> CatalogScope:
        if self.visibility is CatalogVisibility.PRIVATE and self.owner_user_id is None:
            raise ValueError("private catalog scope requires an owner")
        if self.visibility is CatalogVisibility.SHARED and self.owner_user_id is not None:
            raise ValueError("shared catalog scope cannot have an owner")
        return self

    @classmethod
    def private(cls, user_id: UUID) -> CatalogScope:
        return cls(visibility=CatalogVisibility.PRIVATE, owner_user_id=user_id)

    @classmethod
    def shared(cls) -> CatalogScope:
        return cls(visibility=CatalogVisibility.SHARED)

    @property
    def key(self) -> str:
        if self.owner_user_id is None:
            return "shared"
        return f"user:{self.owner_user_id}"


class SourcePostingContent(ImmutableDomainModel):
    """Structured content preserved inside an immutable source observation."""

    availability: JobAvailability = JobAvailability.UNKNOWN
    title: NonEmptyString
    company: NonEmptyString
    country_code: CountryCode | None = None
    city: str | None = None
    state_code: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=3),
        ]
        | None
    ) = None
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


class SourcePostingObservation(ImmutableDomainModel):
    """Immutable version of the data observed for one source publication."""

    observation_id: UUID = Field(default_factory=uuid4)
    source_posting_id: UUID
    observed_at: AwareDatetime
    source_published_at: AwareDatetime | None = None
    original_url: AnyHttpUrl | None = None
    source_reference: NonEmptyString
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    artifact_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    ingestion_method: SourceAccessMethod
    adapter_version: NonEmptyString
    schema_version: NonEmptyString
    content: SourcePostingContent

    @model_validator(mode="after")
    def original_url_has_no_credentials(self) -> SourcePostingObservation:
        _validate_public_url(self.original_url)
        return self


class SourcePosting(DomainModel):
    """Identity and current state of one source-specific publication.

    The last sighting can be newer than the current content observation when a
    remote check confirms an unchanged open publication.
    """

    source_posting_id: UUID = Field(default_factory=uuid4)
    scope: CatalogScope
    source_id: NonEmptyString
    original_id: NonEmptyString
    original_url: AnyHttpUrl | None = None
    first_discovered_at: AwareDatetime
    last_observed_at: AwareDatetime
    last_confirmed_open_at: AwareDatetime | None = None
    availability: JobAvailability = JobAvailability.UNKNOWN
    current_observation_id: UUID
    # ADR-0028, decision 6: derived from the current observation by the
    # catalog use case; compared only by equality.
    duplicate_key: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def valid_projection(self) -> SourcePosting:
        if self.last_observed_at < self.first_discovered_at:
            raise ValueError("last observation cannot precede first discovery")
        if self.last_confirmed_open_at is not None:
            if self.last_confirmed_open_at < self.first_discovered_at:
                raise ValueError("open confirmation cannot precede first discovery")
            if self.last_confirmed_open_at > self.last_observed_at:
                raise ValueError("open confirmation cannot be after last observation")
        _validate_public_url(self.original_url)
        return self

    def identity_key(self) -> tuple[str, str, str]:
        return self.scope.key, self.source_id, self.original_id


class Opportunity(DomainModel):
    """Non-destructive group of source postings that may represent one opening."""

    opportunity_id: UUID = Field(default_factory=uuid4)
    scope: CatalogScope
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
    last_cache_hit_at: AwareDatetime | None = None
    last_data_change_at: AwareDatetime | None = None
    next_allowed_at: AwareDatetime | None = None
    cursor: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    consecutive_failures: int = Field(default=0, ge=0)
    last_error_code: str | None = None
    last_job_id: UUID | None = None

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
        if self.last_cache_hit_at is not None and self.last_attempt_at is None:
            raise ValueError("cache hit requires a recorded attempt")
        return self
