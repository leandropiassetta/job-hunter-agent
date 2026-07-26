"""Use cases for scoped catalog access and private manual job imports."""

from __future__ import annotations

import hashlib
import json
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AnyHttpUrl, AwareDatetime, ConfigDict, Field

from job_hunter.application.catalog_errors import (
    CatalogConflictError,
    CatalogNotFoundError,
    CatalogReferenceError,
)
from job_hunter.application.catalog_uow import CatalogUnitOfWorkFactory
from job_hunter.application.repositories import JobCatalogRepository
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
)
from job_hunter.domain.enums import ConfidenceLevel, SourceAccessMethod
from job_hunter.domain.models import DomainModel

MANUAL_SOURCE_ID = "manual-entry"
MANUAL_ADAPTER_VERSION = "manual-content-1"
CATALOG_SCHEMA_VERSION = "1"


class ImmutableCatalogCommand(DomainModel):
    model_config = ConfigDict(frozen=True)


class ImportManualJobCommand(ImmutableCatalogCommand):
    user_id: UUID
    idempotency_key: str = Field(min_length=1, max_length=200)
    recorded_at: AwareDatetime
    original_url: AnyHttpUrl | None = None
    source_published_at: AwareDatetime | None = None
    source_reference: str = Field(default="manual-input", min_length=1, max_length=500)
    artifact_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    content: SourcePostingContent


class ManualJobImportResult(ImmutableCatalogCommand):
    posting: SourcePosting
    observation: SourcePostingObservation
    opportunity: Opportunity
    posting_created: bool
    observation_created: bool


def _payload_sha256(command: ImportManualJobCommand) -> str:
    canonical = json.dumps(
        {
            "artifact_sha256": command.artifact_sha256,
            "content": command.content.model_dump(mode="json"),
            "original_url": str(command.original_url) if command.original_url else None,
            "source_reference": command.source_reference,
            "source_published_at": (
                command.source_published_at.isoformat()
                if command.source_published_at is not None
                else None
            ),
        },
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def _require_opportunity(
    repository: JobCatalogRepository,
    scope: CatalogScope,
    posting: SourcePosting,
) -> Opportunity:
    opportunity = repository.get_opportunity_by_posting(scope, posting.source_posting_id)
    if opportunity is None:
        raise CatalogReferenceError("source posting has no canonical opportunity")
    return opportunity


class CatalogService:
    """Coordinate canonical catalog operations through one Unit of Work."""

    def __init__(self, unit_of_work_factory: CatalogUnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def import_manual_job(self, command: ImportManualJobCommand) -> ManualJobImportResult:
        scope = CatalogScope.private(command.user_id)
        with self._unit_of_work_factory() as unit_of_work:
            owner = unit_of_work.profiles.get_user_for_update(command.user_id)
            if owner is None:
                raise CatalogReferenceError("manual job import requires an existing user")

            repository = unit_of_work.catalog
            existing = repository.get_posting_by_identity(
                scope,
                MANUAL_SOURCE_ID,
                command.idempotency_key,
            )
            payload_sha256 = _payload_sha256(command)
            if existing is not None:
                result = self._update_existing_manual_job(
                    repository,
                    scope,
                    existing,
                    command,
                    payload_sha256,
                )
            else:
                result = self._create_manual_job(
                    repository,
                    scope,
                    command,
                    payload_sha256,
                )
            unit_of_work.commit()
            return result

    def get_private_opportunity(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> Opportunity:
        scope = CatalogScope.private(user_id)
        with self._unit_of_work_factory() as unit_of_work:
            opportunity = unit_of_work.catalog.get_opportunity(scope, opportunity_id)
            if opportunity is None:
                raise CatalogNotFoundError("opportunity was not found")
            return opportunity

    def list_private_opportunities(self, user_id: UUID) -> list[Opportunity]:
        scope = CatalogScope.private(user_id)
        with self._unit_of_work_factory() as unit_of_work:
            return unit_of_work.catalog.list_opportunities(scope)

    @staticmethod
    def _create_manual_job(
        repository: JobCatalogRepository,
        scope: CatalogScope,
        command: ImportManualJobCommand,
        payload_sha256: str,
    ) -> ManualJobImportResult:
        posting_id = uuid5(
            NAMESPACE_URL,
            f"job-hunter:{scope.key}:{MANUAL_SOURCE_ID}:{command.idempotency_key}",
        )
        observation = SourcePostingObservation(
            source_posting_id=posting_id,
            observed_at=command.recorded_at,
            source_published_at=command.source_published_at,
            original_url=command.original_url,
            source_reference=command.source_reference,
            payload_sha256=payload_sha256,
            artifact_sha256=command.artifact_sha256,
            ingestion_method=SourceAccessMethod.MANUAL_IMPORT,
            adapter_version=MANUAL_ADAPTER_VERSION,
            schema_version=CATALOG_SCHEMA_VERSION,
            content=command.content,
        )
        posting = SourcePosting(
            source_posting_id=posting_id,
            scope=scope,
            source_id=MANUAL_SOURCE_ID,
            original_id=command.idempotency_key,
            original_url=command.original_url,
            first_discovered_at=command.recorded_at,
            last_observed_at=command.recorded_at,
            availability=command.content.availability,
            current_observation_id=observation.observation_id,
        )
        opportunity = Opportunity(
            scope=scope,
            source_posting_ids=(posting.source_posting_id,),
            created_at=command.recorded_at,
            updated_at=command.recorded_at,
            deduplication_confidence=ConfidenceLevel.UNKNOWN,
            deduplication_reasons=("No cross-source grouping was performed.",),
            human_review_required=False,
        )
        repository.save_observation(observation)
        repository.save_posting(posting)
        repository.save_opportunity(opportunity)
        return ManualJobImportResult(
            posting=posting,
            observation=observation,
            opportunity=opportunity,
            posting_created=True,
            observation_created=True,
        )

    @staticmethod
    def _update_existing_manual_job(
        repository: JobCatalogRepository,
        scope: CatalogScope,
        posting: SourcePosting,
        command: ImportManualJobCommand,
        payload_sha256: str,
    ) -> ManualJobImportResult:
        if command.recorded_at < posting.last_observed_at:
            raise CatalogConflictError("manual job import cannot precede the latest observation")
        current = repository.get_observation(scope, posting.current_observation_id)
        if current is None:
            raise CatalogReferenceError("current source posting observation is missing")
        opportunity = _require_opportunity(repository, scope, posting)
        if current.payload_sha256 == payload_sha256:
            return ManualJobImportResult(
                posting=posting,
                observation=current,
                opportunity=opportunity,
                posting_created=False,
                observation_created=False,
            )
        if command.recorded_at == posting.last_observed_at:
            raise CatalogConflictError("a changed manual job requires a later observation time")

        observation = SourcePostingObservation(
            source_posting_id=posting.source_posting_id,
            observed_at=command.recorded_at,
            source_published_at=command.source_published_at,
            original_url=command.original_url,
            source_reference=command.source_reference,
            payload_sha256=payload_sha256,
            artifact_sha256=command.artifact_sha256,
            ingestion_method=SourceAccessMethod.MANUAL_IMPORT,
            adapter_version=MANUAL_ADAPTER_VERSION,
            schema_version=CATALOG_SCHEMA_VERSION,
            content=command.content,
        )
        updated_posting = posting.model_copy(
            update={
                "original_url": command.original_url,
                "last_observed_at": command.recorded_at,
                "availability": command.content.availability,
                "current_observation_id": observation.observation_id,
            }
        )
        repository.save_observation(observation)
        repository.save_posting(updated_posting)
        return ManualJobImportResult(
            posting=updated_posting,
            observation=observation,
            opportunity=opportunity,
            posting_created=False,
            observation_created=True,
        )
