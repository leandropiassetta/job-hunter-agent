"""Use cases for scoped catalog access and private manual job imports."""

from __future__ import annotations

import hashlib
import json
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AnyHttpUrl, AwareDatetime, ConfigDict, Field, field_validator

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
from job_hunter.domain.enums import ConfidenceLevel, JobAvailability, SourceAccessMethod
from job_hunter.domain.models import DomainModel
from job_hunter.scoring.normalization import normalize_text

MANUAL_SOURCE_ID = "manual-entry"
MANUAL_ADAPTER_VERSION = "manual-content-1"
CATALOG_SCHEMA_VERSION = "2"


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


class ImportPublicJobCommand(ImmutableCatalogCommand):
    source_id: str = Field(min_length=1, max_length=100)
    original_id: str = Field(min_length=1, max_length=200)
    recorded_at: AwareDatetime
    original_url: AnyHttpUrl
    source_published_at: AwareDatetime | None = None
    source_reference: str = Field(min_length=1, max_length=500)
    payload_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    artifact_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    ingestion_method: SourceAccessMethod
    adapter_version: str = Field(min_length=1, max_length=100)
    schema_version: str = Field(min_length=1, max_length=50)
    served_from_cache: bool = False
    content: SourcePostingContent

    @field_validator("ingestion_method")
    @classmethod
    def require_permitted_public_method(
        cls,
        value: SourceAccessMethod,
    ) -> SourceAccessMethod:
        permitted_methods = {
            SourceAccessMethod.OFFICIAL_API,
            SourceAccessMethod.PUBLIC_FEED,
            SourceAccessMethod.PUBLIC_PAGE,
            SourceAccessMethod.GENERIC_CONNECTOR,
            SourceAccessMethod.DEDICATED_CONNECTOR,
            SourceAccessMethod.PERMITTED_SEARCH,
        }
        if value not in permitted_methods:
            raise ValueError("public job import requires a permitted public access method")
        return value


class MarkPublicJobAbsentCommand(ImmutableCatalogCommand):
    """Evidence that a complete remote listing did not include one publication."""

    source_id: str = Field(min_length=1, max_length=100)
    original_id: str = Field(min_length=1, max_length=200)
    listed_at: AwareDatetime
    source_reference: str = Field(min_length=1, max_length=500)
    listing_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    ingestion_method: SourceAccessMethod
    adapter_version: str = Field(min_length=1, max_length=100)
    schema_version: str = Field(min_length=1, max_length=50)


# ADR-0027, decision 4: only a posting believed open or unknown can become
# possibly closed; closed and already possibly closed ones are left alone.
_ABSENCE_ELIGIBLE = frozenset({JobAvailability.OPEN, JobAvailability.UNKNOWN})


class PublicJobImportResult(ImmutableCatalogCommand):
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


def _require_opportunity_for_update(
    repository: JobCatalogRepository,
    scope: CatalogScope,
    posting: SourcePosting,
) -> Opportunity:
    """Row-lock and re-read the opportunity before changing it (ADR-0028)."""

    opportunity = _require_opportunity(repository, scope, posting)
    locked = repository.get_opportunity_for_update(scope, opportunity.opportunity_id)
    if locked is None:
        raise CatalogReferenceError("source posting has no canonical opportunity")
    return locked


DUPLICATE_REASON = "Same company and title published by another source."


def catalog_duplicate_key(content: SourcePostingContent) -> str | None:
    """The single definition of the cross-source duplicate key (ADR-0028, decision 6)."""

    company = normalize_text(content.company)
    title = normalize_text(content.title)
    if not company or not title:
        return None
    return hashlib.sha256(f"{company}\x1f{title}".encode()).hexdigest()


def _lock_duplicate_keys(
    repository: JobCatalogRepository,
    scope: CatalogScope,
    posting: SourcePosting | None,
    *contents: SourcePostingContent,
) -> None:
    """Lock every key a write may read or change, in one fixed order.

    The order is posting identity (already held), these keys sorted, then the
    rows of changed opportunities; no path takes them in another order.
    """

    keys = {catalog_duplicate_key(content) for content in contents}
    if posting is not None:
        keys.add(posting.duplicate_key)
        current = repository.get_observation(scope, posting.current_observation_id)
        if current is not None:
            keys.add(catalog_duplicate_key(current.content))
    for key in sorted(key for key in keys if key is not None):
        repository.lock_duplicate_key(scope, key)


def _duplicate_candidate(
    repository: JobCatalogRepository,
    scope: CatalogScope,
    duplicate_key: str | None,
    source_id: str,
) -> Opportunity | None:
    """The single opportunity a new posting may join, under the key lock."""

    if duplicate_key is None:
        return None
    opportunity_ids: list[UUID] = []
    for posting in repository.list_postings_by_duplicate_key(scope, duplicate_key):
        if posting.source_id == source_id:
            continue
        opportunity = repository.get_opportunity_by_posting(scope, posting.source_posting_id)
        if opportunity is not None and opportunity.opportunity_id not in opportunity_ids:
            opportunity_ids.append(opportunity.opportunity_id)
    eligible = [
        opportunity_id
        for opportunity_id in opportunity_ids
        if not _has_source(repository, scope, opportunity_id, source_id)
    ]
    if len(eligible) != 1:
        return None
    locked = repository.get_opportunity_for_update(scope, eligible[0])
    if locked is None or _has_source(repository, scope, locked.opportunity_id, source_id):
        return None
    return locked


def _has_source(
    repository: JobCatalogRepository,
    scope: CatalogScope,
    opportunity_id: UUID,
    source_id: str,
) -> bool:
    opportunity = repository.get_opportunity(scope, opportunity_id)
    if opportunity is None:
        return False
    for posting_id in opportunity.source_posting_ids:
        posting = repository.get_posting(scope, posting_id)
        if posting is not None and posting.source_id == source_id:
            return True
    return False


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

    def import_public_job(self, command: ImportPublicJobCommand) -> PublicJobImportResult:
        scope = CatalogScope.shared()
        with self._unit_of_work_factory() as unit_of_work:
            repository = unit_of_work.catalog
            repository.lock_posting_identity(
                scope,
                command.source_id,
                command.original_id,
            )
            existing = repository.get_posting_by_identity(
                scope,
                command.source_id,
                command.original_id,
            )
            _lock_duplicate_keys(repository, scope, existing, command.content)
            if existing is None:
                result = self._create_public_job(repository, scope, command)
            else:
                result = self._update_existing_public_job(
                    repository,
                    scope,
                    existing,
                    command,
                )
            unit_of_work.commit()
            return result

    def list_absent_public_jobs(
        self,
        source_id: str,
        present_original_ids: frozenset[str],
    ) -> list[str]:
        """Shared postings of the source missing from a complete listing."""

        with self._unit_of_work_factory() as unit_of_work:
            postings = unit_of_work.catalog.list_postings_by_source(
                CatalogScope.shared(),
                source_id,
            )
        return [
            posting.original_id
            for posting in postings
            if posting.original_id not in present_original_ids
            and posting.availability in _ABSENCE_ELIGIBLE
        ]

    def mark_public_job_absent(self, command: MarkPublicJobAbsentCommand) -> bool:
        """Record absence as a new immutable observation (ADR-0027, decision 4).

        Idempotent: returns ``False`` without writing when the posting is no
        longer eligible or already has evidence at or after the listing time.
        """

        scope = CatalogScope.shared()
        with self._unit_of_work_factory() as unit_of_work:
            repository = unit_of_work.catalog
            repository.lock_posting_identity(scope, command.source_id, command.original_id)
            posting = repository.get_posting_by_identity(
                scope,
                command.source_id,
                command.original_id,
            )
            if (
                posting is None
                or posting.availability not in _ABSENCE_ELIGIBLE
                or posting.last_observed_at >= command.listed_at
            ):
                return False
            current = repository.get_observation(scope, posting.current_observation_id)
            if current is None:
                raise CatalogReferenceError("current source posting observation is missing")
            _lock_duplicate_keys(repository, scope, posting)
            opportunity = _require_opportunity_for_update(repository, scope, posting)
            observation = SourcePostingObservation(
                source_posting_id=posting.source_posting_id,
                observed_at=command.listed_at,
                source_published_at=current.source_published_at,
                original_url=current.original_url,
                source_reference=command.source_reference,
                payload_sha256=command.listing_sha256,
                artifact_sha256=None,
                ingestion_method=command.ingestion_method,
                adapter_version=command.adapter_version,
                schema_version=command.schema_version,
                content=current.content.model_copy(
                    update={"availability": JobAvailability.POSSIBLY_CLOSED}
                ),
            )
            repository.save_observation(observation)
            repository.save_posting(
                posting.model_copy(
                    update={
                        "last_observed_at": command.listed_at,
                        "availability": JobAvailability.POSSIBLY_CLOSED,
                        "current_observation_id": observation.observation_id,
                        "duplicate_key": catalog_duplicate_key(current.content),
                    }
                )
            )
            repository.save_opportunity(
                opportunity.model_copy(
                    update={"updated_at": max(opportunity.updated_at, command.listed_at)}
                )
            )
            unit_of_work.commit()
            return True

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
    def _create_public_job(
        repository: JobCatalogRepository,
        scope: CatalogScope,
        command: ImportPublicJobCommand,
    ) -> PublicJobImportResult:
        posting_id = uuid5(
            NAMESPACE_URL,
            f"job-hunter:{scope.key}:{command.source_id}:{command.original_id}",
        )
        observation = SourcePostingObservation(
            source_posting_id=posting_id,
            observed_at=command.recorded_at,
            source_published_at=command.source_published_at,
            original_url=command.original_url,
            source_reference=command.source_reference,
            payload_sha256=command.payload_sha256,
            artifact_sha256=command.artifact_sha256,
            ingestion_method=command.ingestion_method,
            adapter_version=command.adapter_version,
            schema_version=command.schema_version,
            content=command.content,
        )
        confirmed_open_at = (
            command.recorded_at if command.content.availability is JobAvailability.OPEN else None
        )
        duplicate_key = catalog_duplicate_key(command.content)
        posting = SourcePosting(
            source_posting_id=posting_id,
            scope=scope,
            source_id=command.source_id,
            original_id=command.original_id,
            original_url=command.original_url,
            first_discovered_at=command.recorded_at,
            last_observed_at=command.recorded_at,
            last_confirmed_open_at=confirmed_open_at,
            availability=command.content.availability,
            current_observation_id=observation.observation_id,
            duplicate_key=duplicate_key,
        )
        candidate = _duplicate_candidate(repository, scope, duplicate_key, command.source_id)
        if candidate is None:
            opportunity = Opportunity(
                scope=scope,
                source_posting_ids=(posting.source_posting_id,),
                created_at=command.recorded_at,
                updated_at=command.recorded_at,
                deduplication_confidence=ConfidenceLevel.UNKNOWN,
                deduplication_reasons=("No cross-source grouping was performed.",),
                human_review_required=False,
            )
        else:
            # ADR-0028, decision 6: append-only; every channel and URL is kept.
            reasons = tuple(
                reason
                for reason in candidate.deduplication_reasons
                if reason != "No cross-source grouping was performed."
            )
            opportunity = candidate.model_copy(
                update={
                    "source_posting_ids": (
                        *candidate.source_posting_ids,
                        posting.source_posting_id,
                    ),
                    "updated_at": max(candidate.updated_at, command.recorded_at),
                    "deduplication_confidence": ConfidenceLevel.LOW,
                    "deduplication_reasons": (
                        reasons if DUPLICATE_REASON in reasons else (*reasons, DUPLICATE_REASON)
                    ),
                    "human_review_required": True,
                }
            )
        repository.save_observation(observation)
        repository.save_posting(posting)
        repository.save_opportunity(opportunity)
        return PublicJobImportResult(
            posting=posting,
            observation=observation,
            opportunity=opportunity,
            posting_created=True,
            observation_created=True,
        )

    @staticmethod
    def _update_existing_public_job(
        repository: JobCatalogRepository,
        scope: CatalogScope,
        posting: SourcePosting,
        command: ImportPublicJobCommand,
    ) -> PublicJobImportResult:
        older_than_latest = command.recorded_at < posting.last_observed_at
        if older_than_latest and not command.served_from_cache:
            raise CatalogConflictError("public job import cannot precede the latest observation")
        current = repository.get_observation(scope, posting.current_observation_id)
        if current is None:
            raise CatalogReferenceError("current source posting observation is missing")
        opportunity = _require_opportunity(repository, scope, posting)
        if older_than_latest or (
            current.payload_sha256 == command.payload_sha256
            and current.artifact_sha256 == command.artifact_sha256
            and current.ingestion_method is command.ingestion_method
            and current.adapter_version == command.adapter_version
            and current.schema_version == command.schema_version
            and current.source_reference == command.source_reference
        ):
            current_key = catalog_duplicate_key(current.content)
            if (
                not command.served_from_cache
                and posting.availability is JobAvailability.OPEN
                and command.recorded_at > posting.last_observed_at
            ):
                # The payload is identical; only its verification time changed.
                posting = posting.model_copy(
                    update={
                        "last_observed_at": command.recorded_at,
                        "last_confirmed_open_at": command.recorded_at,
                        "duplicate_key": current_key,
                    }
                )
                repository.save_posting(posting)
            elif posting.duplicate_key != current_key:
                # Postings stored before ADR-0028 receive their key here.
                posting = posting.model_copy(update={"duplicate_key": current_key})
                repository.save_posting(posting)
            return PublicJobImportResult(
                posting=posting,
                observation=current,
                opportunity=opportunity,
                posting_created=False,
                observation_created=False,
            )
        if command.recorded_at == posting.last_observed_at:
            raise CatalogConflictError("a changed public job requires a later observation time")

        observation = SourcePostingObservation(
            source_posting_id=posting.source_posting_id,
            observed_at=command.recorded_at,
            source_published_at=command.source_published_at,
            original_url=command.original_url,
            source_reference=command.source_reference,
            payload_sha256=command.payload_sha256,
            artifact_sha256=command.artifact_sha256,
            ingestion_method=command.ingestion_method,
            adapter_version=command.adapter_version,
            schema_version=command.schema_version,
            content=command.content,
        )
        confirmed_open_at = posting.last_confirmed_open_at
        if command.content.availability is JobAvailability.OPEN:
            confirmed_open_at = command.recorded_at
        opportunity = _require_opportunity_for_update(repository, scope, posting)
        updated_posting = posting.model_copy(
            update={
                "original_url": command.original_url,
                "last_observed_at": command.recorded_at,
                "last_confirmed_open_at": confirmed_open_at,
                "availability": command.content.availability,
                "current_observation_id": observation.observation_id,
                "duplicate_key": catalog_duplicate_key(command.content),
            }
        )
        updated_opportunity = opportunity.model_copy(
            update={"updated_at": max(opportunity.updated_at, command.recorded_at)}
        )
        repository.save_observation(observation)
        repository.save_posting(updated_posting)
        repository.save_opportunity(updated_opportunity)
        return PublicJobImportResult(
            posting=updated_posting,
            observation=observation,
            opportunity=updated_opportunity,
            posting_created=False,
            observation_created=True,
        )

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
