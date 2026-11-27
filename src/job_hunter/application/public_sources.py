"""Port and use case for manually synchronizing one permitted public source."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import (
    AnyHttpUrl,
    AwareDatetime,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from job_hunter.application.catalog import CatalogService, ImportPublicJobCommand
from job_hunter.application.catalog_errors import (
    CatalogConcurrencyError,
    CatalogError,
    CatalogPersistenceError,
)
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import SourceAccessMethod
from job_hunter.domain.models import DomainModel


class ImmutablePublicSourceModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class PublicJobRecord(ImmutablePublicSourceModel):
    original_id: str = Field(min_length=1, max_length=200)
    original_url: AnyHttpUrl
    source_published_at: AwareDatetime | None = None
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    artifact_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    content: SourcePostingContent


class PublicCollectionError(ImmutablePublicSourceModel):
    original_id: str | None = Field(default=None, max_length=200)
    code: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=500)
    retryable: bool = False


class PublicCollectionBatch(ImmutablePublicSourceModel):
    source_id: str = Field(min_length=1, max_length=100)
    retrieved_at: AwareDatetime
    source_reference: str = Field(min_length=1, max_length=500)
    ingestion_method: SourceAccessMethod
    adapter_version: str = Field(min_length=1, max_length=100)
    schema_version: str = Field(min_length=1, max_length=50)
    response_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    total_reported: int = Field(ge=0)
    served_from_cache: bool = False
    cache_stored_at: AwareDatetime | None = None
    records: tuple[PublicJobRecord, ...] = ()
    errors: tuple[PublicCollectionError, ...] = ()

    @model_validator(mode="after")
    def records_have_unique_source_identity(self) -> PublicCollectionBatch:
        identities = [record.original_id for record in self.records]
        if len(identities) != len(set(identities)):
            raise ValueError("public collection records must have unique original ids")
        if len(self.records) + len(self.errors) > self.total_reported:
            raise ValueError("processed records cannot exceed the reported source total")
        if self.served_from_cache != (self.cache_stored_at is not None):
            raise ValueError("cache marker and storage time must agree")
        return self


class PublicSourceBatchCacheEntry(ImmutablePublicSourceModel):
    cache_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_id: str = Field(min_length=1, max_length=100)
    stored_at: AwareDatetime
    expires_at: AwareDatetime
    batch: PublicCollectionBatch

    @model_validator(mode="after")
    def valid_cache_entry(self) -> PublicSourceBatchCacheEntry:
        if self.expires_at < self.stored_at:
            raise ValueError("cache expiration cannot precede storage")
        if self.batch.source_id != self.source_id:
            raise ValueError("cache entry source must match its batch")
        if self.batch.served_from_cache:
            raise ValueError("a cached batch must preserve its original remote origin")
        return self


class PublicSourceConnector(Protocol):
    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch: ...


class PublicSourceConnectorError(RuntimeError):
    """Base error for failures that prevent obtaining a trustworthy batch."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "connector_error",
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class PublicImportStatus(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    UNCHANGED = "unchanged"


class PublicImportOutcome(ImmutablePublicSourceModel):
    original_id: str
    posting_id: UUID
    opportunity_id: UUID
    status: PublicImportStatus


class PublicSourceSyncResult(ImmutablePublicSourceModel):
    source_id: str
    retrieved_at: AwareDatetime
    response_sha256: str
    total_reported: int
    created_count: int = Field(ge=0)
    updated_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)
    outcomes: tuple[PublicImportOutcome, ...] = ()
    errors: tuple[PublicCollectionError, ...] = ()

    @model_validator(mode="after")
    def counts_match_outcomes(self) -> PublicSourceSyncResult:
        processed_count = self.created_count + self.updated_count + self.unchanged_count
        if processed_count != len(self.outcomes):
            raise ValueError("public synchronization counts must match import outcomes")
        if len(self.outcomes) + len(self.errors) > self.total_reported:
            raise ValueError("public synchronization result exceeds the source total")
        return self


class PublicSourceSyncService:
    """Collect first, then commit each valid publication independently."""

    def __init__(
        self,
        connector: PublicSourceConnector,
        catalog_service: CatalogService,
    ) -> None:
        self._connector = connector
        self._catalog_service = catalog_service

    async def synchronize(
        self,
        *,
        retrieved_at: AwareDatetime,
    ) -> PublicSourceSyncResult:
        batch = await self._connector.collect(retrieved_at=retrieved_at)
        return self.import_batch(batch)

    def import_batch(
        self,
        batch: PublicCollectionBatch,
    ) -> PublicSourceSyncResult:
        outcomes: list[PublicImportOutcome] = []
        errors = list(batch.errors)
        created_count = 0
        updated_count = 0
        unchanged_count = 0

        for record in batch.records:
            try:
                imported = self._catalog_service.import_public_job(
                    ImportPublicJobCommand(
                        source_id=batch.source_id,
                        original_id=record.original_id,
                        recorded_at=batch.retrieved_at,
                        original_url=record.original_url,
                        source_published_at=record.source_published_at,
                        source_reference=batch.source_reference,
                        payload_sha256=record.payload_sha256,
                        artifact_sha256=record.artifact_sha256,
                        ingestion_method=batch.ingestion_method,
                        adapter_version=batch.adapter_version,
                        schema_version=batch.schema_version,
                        served_from_cache=batch.served_from_cache,
                        content=record.content,
                    )
                )
            except (CatalogError, ValidationError) as error:
                error_code = (
                    "catalog_input_invalid"
                    if isinstance(error, ValidationError)
                    else "catalog_import_failed"
                )
                errors.append(
                    PublicCollectionError(
                        original_id=record.original_id,
                        code=error_code,
                        message=(
                            "public record is incompatible with the canonical catalog"
                            if isinstance(error, ValidationError)
                            else str(error)
                        ),
                        retryable=isinstance(
                            error,
                            (CatalogConcurrencyError, CatalogPersistenceError),
                        ),
                    )
                )
                continue

            if imported.posting_created:
                status = PublicImportStatus.CREATED
                created_count += 1
            elif imported.observation_created:
                status = PublicImportStatus.UPDATED
                updated_count += 1
            else:
                status = PublicImportStatus.UNCHANGED
                unchanged_count += 1
            outcomes.append(
                PublicImportOutcome(
                    original_id=record.original_id,
                    posting_id=imported.posting.source_posting_id,
                    opportunity_id=imported.opportunity.opportunity_id,
                    status=status,
                )
            )

        return PublicSourceSyncResult(
            source_id=batch.source_id,
            retrieved_at=batch.retrieved_at,
            response_sha256=batch.response_sha256,
            total_reported=batch.total_reported,
            created_count=created_count,
            updated_count=updated_count,
            unchanged_count=unchanged_count,
            outcomes=tuple(outcomes),
            errors=tuple(errors),
        )
