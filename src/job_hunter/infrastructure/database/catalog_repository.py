"""SQLAlchemy adapter for canonical scoped catalog records."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from pydantic import AnyHttpUrl, ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.catalog_errors import (
    CatalogConflictError,
    CatalogDuplicateError,
    CatalogPersistenceError,
    CatalogReferenceError,
)
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
)
from job_hunter.domain.enums import (
    CatalogVisibility,
    ConfidenceLevel,
    JobAvailability,
    SourceAccessMethod,
)
from job_hunter.infrastructure.database.catalog_models import (
    CatalogOpportunityPostingRecord,
    CatalogOpportunityRecord,
    CatalogSourcePostingObservationRecord,
    CatalogSourcePostingRecord,
)
from job_hunter.infrastructure.database.errors import raise_catalog_store_error


def _scope_from_record(
    *,
    visibility: str,
    owner_user_id: UUID | None,
) -> CatalogScope:
    return CatalogScope(
        visibility=CatalogVisibility(visibility),
        owner_user_id=owner_user_id,
    )


def _posting_from_record(record: CatalogSourcePostingRecord) -> SourcePosting:
    try:
        return SourcePosting(
            source_posting_id=record.source_posting_id,
            scope=_scope_from_record(
                visibility=record.visibility,
                owner_user_id=record.owner_user_id,
            ),
            source_id=record.source_id,
            original_id=record.original_id,
            original_url=(
                AnyHttpUrl(record.original_url) if record.original_url is not None else None
            ),
            first_discovered_at=record.first_discovered_at,
            last_observed_at=record.last_observed_at,
            last_confirmed_open_at=record.last_confirmed_open_at,
            availability=JobAvailability(record.availability),
            current_observation_id=record.current_observation_id,
            duplicate_key=record.duplicate_key,
        )
    except (ValidationError, ValueError) as error:
        raise CatalogPersistenceError("stored source posting is invalid") from error


def _observation_from_record(
    record: CatalogSourcePostingObservationRecord,
) -> SourcePostingObservation:
    try:
        return SourcePostingObservation(
            observation_id=record.observation_id,
            source_posting_id=record.source_posting_id,
            observed_at=record.observed_at,
            source_published_at=record.source_published_at,
            original_url=(
                AnyHttpUrl(record.original_url) if record.original_url is not None else None
            ),
            source_reference=record.source_reference,
            payload_sha256=record.payload_sha256,
            artifact_sha256=record.artifact_sha256,
            ingestion_method=SourceAccessMethod(record.ingestion_method),
            adapter_version=record.adapter_version,
            schema_version=record.schema_version,
            content=SourcePostingContent.model_validate(record.content),
        )
    except (ValidationError, ValueError) as error:
        raise CatalogPersistenceError("stored source observation is invalid") from error


def _opportunity_from_record(
    record: CatalogOpportunityRecord,
    posting_ids: tuple[UUID, ...],
) -> Opportunity:
    try:
        return Opportunity(
            opportunity_id=record.opportunity_id,
            scope=_scope_from_record(
                visibility=record.visibility,
                owner_user_id=record.owner_user_id,
            ),
            source_posting_ids=posting_ids,
            created_at=record.created_at,
            updated_at=record.updated_at,
            deduplication_confidence=ConfidenceLevel(record.deduplication_confidence),
            deduplication_reasons=tuple(record.deduplication_reasons),
            human_review_required=record.human_review_required,
        )
    except (ValidationError, ValueError) as error:
        raise CatalogPersistenceError("stored opportunity is invalid") from error


def _json_content(content: SourcePostingContent) -> dict[str, Any]:
    return content.model_dump(mode="json")


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except SQLAlchemyError as error:
        raise_catalog_store_error(error)


class SqlAlchemyJobCatalogRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_posting_identity(
        self,
        scope: CatalogScope,
        source_id: str,
        original_id: str,
    ) -> None:
        identity = f"{scope.key}\x1f{source_id}\x1f{original_id}"
        statement = text("SELECT pg_advisory_xact_lock(hashtextextended(:catalog_identity, 0))")
        _store_call(
            lambda: self._session.execute(
                statement,
                {"catalog_identity": identity},
            )
        )

    def save_observation(self, observation: SourcePostingObservation) -> None:
        existing = _store_call(
            lambda: self._session.get(
                CatalogSourcePostingObservationRecord,
                observation.observation_id,
            )
        )
        if existing is not None:
            if _observation_from_record(existing) == observation:
                return
            raise CatalogConflictError(
                "an observation identifier cannot be reused with different data"
            )
        self._session.add(
            CatalogSourcePostingObservationRecord(
                observation_id=observation.observation_id,
                source_posting_id=observation.source_posting_id,
                observed_at=observation.observed_at,
                source_published_at=observation.source_published_at,
                original_url=(
                    str(observation.original_url) if observation.original_url is not None else None
                ),
                source_reference=observation.source_reference,
                payload_sha256=observation.payload_sha256,
                artifact_sha256=observation.artifact_sha256,
                ingestion_method=observation.ingestion_method.value,
                adapter_version=observation.adapter_version,
                schema_version=observation.schema_version,
                content=_json_content(observation.content),
            )
        )
        self._flush()

    def get_observation(
        self,
        scope: CatalogScope,
        observation_id: UUID,
    ) -> SourcePostingObservation | None:
        statement = (
            select(CatalogSourcePostingObservationRecord)
            .join(
                CatalogSourcePostingRecord,
                CatalogSourcePostingRecord.source_posting_id
                == CatalogSourcePostingObservationRecord.source_posting_id,
            )
            .where(
                CatalogSourcePostingObservationRecord.observation_id == observation_id,
                CatalogSourcePostingRecord.scope_key == scope.key,
            )
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _observation_from_record(record) if record is not None else None

    def list_observations(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> list[SourcePostingObservation]:
        statement = (
            select(CatalogSourcePostingObservationRecord)
            .join(
                CatalogSourcePostingRecord,
                CatalogSourcePostingRecord.source_posting_id
                == CatalogSourcePostingObservationRecord.source_posting_id,
            )
            .where(
                CatalogSourcePostingObservationRecord.source_posting_id == source_posting_id,
                CatalogSourcePostingRecord.scope_key == scope.key,
            )
            .order_by(
                CatalogSourcePostingObservationRecord.observed_at,
                CatalogSourcePostingObservationRecord.observation_id,
            )
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_observation_from_record(record) for record in records]

    def save_posting(self, posting: SourcePosting) -> None:
        observation = _store_call(
            lambda: self._session.get(
                CatalogSourcePostingObservationRecord,
                posting.current_observation_id,
            )
        )
        if observation is None:
            raise CatalogReferenceError("source posting references an unknown observation")
        if observation.source_posting_id != posting.source_posting_id:
            raise CatalogReferenceError(
                "source posting references an observation owned by another posting"
            )
        if observation.observed_at != posting.last_observed_at and not (
            posting.availability is JobAvailability.OPEN
            and observation.observed_at < posting.last_observed_at
            and posting.last_confirmed_open_at == posting.last_observed_at
        ):
            raise CatalogConflictError(
                "a source posting time after its current observation requires open confirmation"
            )
        if JobAvailability(observation.content["availability"]) != posting.availability:
            raise CatalogConflictError(
                "source posting availability must match its current observation"
            )
        observation_url = (
            AnyHttpUrl(observation.original_url) if observation.original_url is not None else None
        )
        if observation_url != posting.original_url:
            raise CatalogConflictError("source posting URL must match its current observation")

        identity_statement = select(CatalogSourcePostingRecord.source_posting_id).where(
            CatalogSourcePostingRecord.scope_key == posting.scope.key,
            CatalogSourcePostingRecord.source_id == posting.source_id,
            CatalogSourcePostingRecord.original_id == posting.original_id,
        )
        identity_owner = _store_call(lambda: self._session.scalar(identity_statement))
        if identity_owner is not None and identity_owner != posting.source_posting_id:
            raise CatalogDuplicateError(
                "scope, source and original id already identify another posting"
            )

        record = _store_call(
            lambda: self._session.get(
                CatalogSourcePostingRecord,
                posting.source_posting_id,
            )
        )
        if record is None:
            record = CatalogSourcePostingRecord(
                source_posting_id=posting.source_posting_id,
                scope_key=posting.scope.key,
                visibility=posting.scope.visibility.value,
                owner_user_id=posting.scope.owner_user_id,
                source_id=posting.source_id,
                original_id=posting.original_id,
                original_url=str(posting.original_url) if posting.original_url else None,
                first_discovered_at=posting.first_discovered_at,
                last_observed_at=posting.last_observed_at,
                last_confirmed_open_at=posting.last_confirmed_open_at,
                availability=posting.availability.value,
                current_observation_id=posting.current_observation_id,
                duplicate_key=posting.duplicate_key,
            )
            self._session.add(record)
        else:
            current = _posting_from_record(record)
            if current.identity_key() != posting.identity_key():
                raise CatalogConflictError("source posting identity cannot be changed")
            if current.first_discovered_at != posting.first_discovered_at:
                raise CatalogConflictError("source posting discovery time cannot be changed")
            if posting.last_observed_at < current.last_observed_at:
                raise CatalogConflictError("source posting observation time cannot move backwards")
            if posting.current_observation_id != current.current_observation_id:
                current_observation = _store_call(
                    lambda: self._session.get(
                        CatalogSourcePostingObservationRecord,
                        current.current_observation_id,
                    )
                )
                if current_observation is None:
                    raise CatalogReferenceError("stored current observation is missing")
                if observation.observed_at <= current.last_observed_at:
                    raise CatalogConflictError(
                        "a new current observation must be later than the previous one"
                    )
            record.original_url = str(posting.original_url) if posting.original_url else None
            record.last_observed_at = posting.last_observed_at
            record.last_confirmed_open_at = posting.last_confirmed_open_at
            record.availability = posting.availability.value
            record.current_observation_id = posting.current_observation_id
            record.duplicate_key = posting.duplicate_key
        self._flush()

    def get_posting(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> SourcePosting | None:
        statement = select(CatalogSourcePostingRecord).where(
            CatalogSourcePostingRecord.scope_key == scope.key,
            CatalogSourcePostingRecord.source_posting_id == source_posting_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _posting_from_record(record) if record is not None else None

    def get_posting_for_share(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> SourcePosting | None:
        statement = (
            select(CatalogSourcePostingRecord)
            .where(
                CatalogSourcePostingRecord.scope_key == scope.key,
                CatalogSourcePostingRecord.source_posting_id == source_posting_id,
            )
            .with_for_update(read=True)
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _posting_from_record(record) if record is not None else None

    def get_posting_by_identity(
        self,
        scope: CatalogScope,
        source_id: str,
        original_id: str,
    ) -> SourcePosting | None:
        statement = select(CatalogSourcePostingRecord).where(
            CatalogSourcePostingRecord.scope_key == scope.key,
            CatalogSourcePostingRecord.source_id == source_id,
            CatalogSourcePostingRecord.original_id == original_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _posting_from_record(record) if record is not None else None

    def list_postings(self, scope: CatalogScope) -> list[SourcePosting]:
        statement = (
            select(CatalogSourcePostingRecord)
            .where(CatalogSourcePostingRecord.scope_key == scope.key)
            .order_by(
                CatalogSourcePostingRecord.source_id,
                CatalogSourcePostingRecord.original_id,
            )
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_posting_from_record(record) for record in records]

    def lock_duplicate_key(self, scope: CatalogScope, duplicate_key: str) -> None:
        identity = f"duplicate\x1f{scope.key}\x1f{duplicate_key}"
        statement = text("SELECT pg_advisory_xact_lock(hashtextextended(:duplicate_identity, 0))")
        _store_call(lambda: self._session.execute(statement, {"duplicate_identity": identity}))

    def list_postings_by_duplicate_key(
        self,
        scope: CatalogScope,
        duplicate_key: str,
    ) -> list[SourcePosting]:
        statement = (
            select(CatalogSourcePostingRecord)
            .where(
                CatalogSourcePostingRecord.scope_key == scope.key,
                CatalogSourcePostingRecord.duplicate_key == duplicate_key,
            )
            .order_by(CatalogSourcePostingRecord.source_id, CatalogSourcePostingRecord.original_id)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_posting_from_record(record) for record in records]

    def get_opportunity_for_update(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None:
        return self._opportunity_from_id(scope, opportunity_id, for_update=True)

    def list_postings_by_source(
        self,
        scope: CatalogScope,
        source_id: str,
    ) -> list[SourcePosting]:
        statement = (
            select(CatalogSourcePostingRecord)
            .where(
                CatalogSourcePostingRecord.scope_key == scope.key,
                CatalogSourcePostingRecord.source_id == source_id,
            )
            .order_by(CatalogSourcePostingRecord.original_id)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_posting_from_record(record) for record in records]

    def save_opportunity(self, opportunity: Opportunity) -> None:
        for posting_id in opportunity.source_posting_ids:
            posting = self.get_posting(opportunity.scope, posting_id)
            if posting is None:
                raise CatalogReferenceError(
                    "opportunity references an unknown or foreign source posting"
                )

        record = _store_call(
            lambda: self._session.get(
                CatalogOpportunityRecord,
                opportunity.opportunity_id,
            )
        )
        if record is None:
            record = CatalogOpportunityRecord(
                opportunity_id=opportunity.opportunity_id,
                scope_key=opportunity.scope.key,
                visibility=opportunity.scope.visibility.value,
                owner_user_id=opportunity.scope.owner_user_id,
                created_at=opportunity.created_at,
                updated_at=opportunity.updated_at,
                deduplication_confidence=opportunity.deduplication_confidence.value,
                deduplication_reasons=list(opportunity.deduplication_reasons),
                human_review_required=opportunity.human_review_required,
            )
            self._session.add(record)
            existing_posting_ids: set[UUID] = set()
            self._flush()
        else:
            existing = self._opportunity_from_id(opportunity.scope, opportunity.opportunity_id)
            if existing is None:
                raise CatalogConflictError("opportunity scope cannot be changed")
            if not set(existing.source_posting_ids).issubset(opportunity.source_posting_ids):
                raise CatalogConflictError("opportunity source posting history is append-only")
            if existing.created_at != opportunity.created_at:
                raise CatalogConflictError("opportunity creation time cannot be changed")
            record.updated_at = opportunity.updated_at
            record.deduplication_confidence = opportunity.deduplication_confidence.value
            record.deduplication_reasons = list(opportunity.deduplication_reasons)
            record.human_review_required = opportunity.human_review_required
            existing_posting_ids = set(existing.source_posting_ids)

        for posting_id in opportunity.source_posting_ids:
            if posting_id not in existing_posting_ids:
                self._session.add(
                    CatalogOpportunityPostingRecord(
                        opportunity_id=opportunity.opportunity_id,
                        source_posting_id=posting_id,
                        scope_key=opportunity.scope.key,
                    )
                )
        self._flush()

    def get_opportunity(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None:
        return self._opportunity_from_id(scope, opportunity_id)

    def get_opportunity_for_share(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None:
        return self._opportunity_from_id(scope, opportunity_id, for_share=True)

    def get_opportunity_by_posting(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> Opportunity | None:
        statement = select(CatalogOpportunityPostingRecord.opportunity_id).where(
            CatalogOpportunityPostingRecord.scope_key == scope.key,
            CatalogOpportunityPostingRecord.source_posting_id == source_posting_id,
        )
        opportunity_id = _store_call(lambda: self._session.scalar(statement))
        if opportunity_id is None:
            return None
        return self._opportunity_from_id(scope, opportunity_id)

    def list_opportunities(self, scope: CatalogScope) -> list[Opportunity]:
        statement = (
            select(CatalogOpportunityRecord)
            .where(CatalogOpportunityRecord.scope_key == scope.key)
            .order_by(CatalogOpportunityRecord.created_at, CatalogOpportunityRecord.opportunity_id)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        if not records:
            return []
        membership_statement = (
            select(
                CatalogOpportunityPostingRecord.opportunity_id,
                CatalogOpportunityPostingRecord.source_posting_id,
            )
            .where(CatalogOpportunityPostingRecord.scope_key == scope.key)
            .order_by(
                CatalogOpportunityPostingRecord.opportunity_id,
                CatalogOpportunityPostingRecord.source_posting_id,
            )
        )
        memberships = _store_call(lambda: self._session.execute(membership_statement).all())
        posting_ids_by_opportunity: dict[UUID, list[UUID]] = {}
        for opportunity_id, source_posting_id in memberships:
            posting_ids_by_opportunity.setdefault(opportunity_id, []).append(source_posting_id)
        return [
            _opportunity_from_record(
                record,
                tuple(posting_ids_by_opportunity.get(record.opportunity_id, [])),
            )
            for record in records
        ]

    def _opportunity_from_id(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
        *,
        for_share: bool = False,
        for_update: bool = False,
    ) -> Opportunity | None:
        statement = select(CatalogOpportunityRecord).where(
            CatalogOpportunityRecord.scope_key == scope.key,
            CatalogOpportunityRecord.opportunity_id == opportunity_id,
        )
        if for_share:
            statement = statement.with_for_update(read=True)
        if for_update:
            # Re-read after the row lock: a writer may have committed meanwhile.
            statement = statement.with_for_update().execution_options(populate_existing=True)
        record = _store_call(lambda: self._session.scalar(statement))
        if record is None:
            return None
        membership_statement = (
            select(CatalogOpportunityPostingRecord.source_posting_id)
            .where(
                CatalogOpportunityPostingRecord.scope_key == scope.key,
                CatalogOpportunityPostingRecord.opportunity_id == opportunity_id,
            )
            .order_by(CatalogOpportunityPostingRecord.source_posting_id)
        )
        posting_ids = tuple(_store_call(lambda: self._session.scalars(membership_statement).all()))
        return _opportunity_from_record(record, posting_ids)

    def _flush(self) -> None:
        try:
            self._session.flush()
        except SQLAlchemyError as error:
            raise_catalog_store_error(error)
