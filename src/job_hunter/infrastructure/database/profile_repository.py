"""SQLAlchemy adapter for canonical Profile records."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.profile_errors import (
    ProfileConcurrencyError,
    ProfileConflictError,
    ProfileDuplicateError,
    ProfilePersistenceError,
    ProfileReferenceError,
)
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import (
    PreferenceContent,
    PreferenceVersion,
    ProfileSource,
    ResumeContent,
    ResumeVersion,
    User,
)
from job_hunter.infrastructure.database.errors import raise_profile_store_error
from job_hunter.infrastructure.database.models import (
    PreferenceVersionRecord,
    ProfileUserRecord,
    ResumeVersionRecord,
)


def _user_from_record(record: ProfileUserRecord) -> User:
    try:
        return User(
            user_id=record.user_id,
            display_name=record.display_name,
            created_at=record.created_at,
            updated_at=record.updated_at,
            revision=record.revision,
            active_resume_version_id=record.active_resume_version_id,
            active_preference_version_id=record.active_preference_version_id,
        )
    except ValidationError as error:
        raise ProfilePersistenceError("stored Profile user is invalid") from error


def _source_from_record(
    *,
    kind: str,
    reference: str,
    content_sha256: str,
    artifact_sha256: str | None,
) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind(kind),
        reference=reference,
        content_sha256=content_sha256,
        artifact_sha256=artifact_sha256,
    )


def _resume_from_record(record: ResumeVersionRecord) -> ResumeVersion:
    try:
        return ResumeVersion(
            resume_version_id=record.resume_version_id,
            user_id=record.user_id,
            version_number=record.version_number,
            schema_version=record.schema_version,
            created_at=record.created_at,
            created_by=record.created_by,
            source=_source_from_record(
                kind=record.source_kind,
                reference=record.source_reference,
                content_sha256=record.content_sha256,
                artifact_sha256=record.artifact_sha256,
            ),
            content=ResumeContent.model_validate(record.content),
        )
    except (ValidationError, ValueError) as error:
        raise ProfilePersistenceError("stored resume version is invalid") from error


def _preference_from_record(record: PreferenceVersionRecord) -> PreferenceVersion:
    try:
        return PreferenceVersion(
            preference_version_id=record.preference_version_id,
            user_id=record.user_id,
            version_number=record.version_number,
            schema_version=record.schema_version,
            created_at=record.created_at,
            created_by=record.created_by,
            source=_source_from_record(
                kind=record.source_kind,
                reference=record.source_reference,
                content_sha256=record.content_sha256,
                artifact_sha256=record.artifact_sha256,
            ),
            content=PreferenceContent.model_validate(record.content),
        )
    except (ValidationError, ValueError) as error:
        raise ProfilePersistenceError("stored preference version is invalid") from error


def _json_content(content: ResumeContent | PreferenceContent) -> dict[str, Any]:
    return content.model_dump(mode="json")


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except SQLAlchemyError as error:
        raise_profile_store_error(error)


class SqlAlchemyProfileRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save_user(self, user: User) -> None:
        record = _store_call(lambda: self._session.get(ProfileUserRecord, user.user_id))
        if record is None:
            if user.revision != 0:
                raise ProfileConcurrencyError("a new user must begin at revision zero")
            record = ProfileUserRecord(
                user_id=user.user_id,
                display_name=user.display_name,
                created_at=user.created_at,
                updated_at=user.updated_at,
                revision=user.revision,
                active_resume_version_id=user.active_resume_version_id,
                active_preference_version_id=user.active_preference_version_id,
            )
            self._session.add(record)
        else:
            existing = _user_from_record(record)
            if existing == user:
                return
            if user.created_at != existing.created_at:
                raise ProfileConflictError("user creation time cannot be changed")
            if user.revision != existing.revision + 1:
                raise ProfileConcurrencyError("user revision must advance exactly once")
            if user.updated_at < existing.updated_at:
                raise ProfileConcurrencyError("user update time cannot move backwards")
            record.display_name = user.display_name
            record.updated_at = user.updated_at
            record.revision = user.revision
            record.active_resume_version_id = user.active_resume_version_id
            record.active_preference_version_id = user.active_preference_version_id
        self._flush()

    def get_user(self, user_id: UUID) -> User | None:
        record = _store_call(lambda: self._session.get(ProfileUserRecord, user_id))
        return _user_from_record(record) if record is not None else None

    def get_user_for_share(self, user_id: UUID) -> User | None:
        statement = (
            select(ProfileUserRecord)
            .where(ProfileUserRecord.user_id == user_id)
            .with_for_update(read=True)
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _user_from_record(record) if record is not None else None

    def get_user_for_update(self, user_id: UUID) -> User | None:
        statement = (
            select(ProfileUserRecord).where(ProfileUserRecord.user_id == user_id).with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _user_from_record(record) if record is not None else None

    def save_resume_version(self, version: ResumeVersion) -> None:
        user = self.get_user(version.user_id)
        if user is None:
            raise ProfileReferenceError("profile version references an unknown user")
        if version.created_at < user.created_at:
            raise ProfileConflictError("resume version cannot precede user creation")
        existing_version = _store_call(
            lambda: self._session.get(
                ResumeVersionRecord,
                version.resume_version_id,
            )
        )
        if existing_version is not None:
            raise ProfileDuplicateError("resume version identifier already exists")
        expected_number = self._next_resume_version_number(version.user_id)
        if version.version_number != expected_number:
            raise ProfileConcurrencyError("resume versions must be sequential")

        self._session.add(
            ResumeVersionRecord(
                resume_version_id=version.resume_version_id,
                user_id=version.user_id,
                version_number=version.version_number,
                schema_version=version.schema_version,
                created_at=version.created_at,
                created_by=version.created_by,
                source_kind=version.source.kind.value,
                source_reference=version.source.reference,
                content_sha256=version.source.content_sha256,
                artifact_sha256=version.source.artifact_sha256,
                content=_json_content(version.content),
            )
        )
        self._flush()

    def get_resume_version(
        self,
        user_id: UUID,
        resume_version_id: UUID,
    ) -> ResumeVersion | None:
        statement = select(ResumeVersionRecord).where(
            ResumeVersionRecord.user_id == user_id,
            ResumeVersionRecord.resume_version_id == resume_version_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _resume_from_record(record) if record is not None else None

    def list_resume_versions(self, user_id: UUID) -> list[ResumeVersion]:
        statement = (
            select(ResumeVersionRecord)
            .where(ResumeVersionRecord.user_id == user_id)
            .order_by(ResumeVersionRecord.version_number)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_resume_from_record(record) for record in records]

    def save_preference_version(self, version: PreferenceVersion) -> None:
        user = self.get_user(version.user_id)
        if user is None:
            raise ProfileReferenceError("profile version references an unknown user")
        if version.created_at < user.created_at:
            raise ProfileConflictError("preference version cannot precede user creation")
        existing_version = _store_call(
            lambda: self._session.get(
                PreferenceVersionRecord,
                version.preference_version_id,
            )
        )
        if existing_version is not None:
            raise ProfileDuplicateError("preference version identifier already exists")
        expected_number = self._next_preference_version_number(version.user_id)
        if version.version_number != expected_number:
            raise ProfileConcurrencyError("preference versions must be sequential")

        self._session.add(
            PreferenceVersionRecord(
                preference_version_id=version.preference_version_id,
                user_id=version.user_id,
                version_number=version.version_number,
                schema_version=version.schema_version,
                created_at=version.created_at,
                created_by=version.created_by,
                source_kind=version.source.kind.value,
                source_reference=version.source.reference,
                content_sha256=version.source.content_sha256,
                artifact_sha256=version.source.artifact_sha256,
                content=_json_content(version.content),
            )
        )
        self._flush()

    def get_preference_version(
        self,
        user_id: UUID,
        preference_version_id: UUID,
    ) -> PreferenceVersion | None:
        statement = select(PreferenceVersionRecord).where(
            PreferenceVersionRecord.user_id == user_id,
            PreferenceVersionRecord.preference_version_id == preference_version_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _preference_from_record(record) if record is not None else None

    def list_preference_versions(self, user_id: UUID) -> list[PreferenceVersion]:
        statement = (
            select(PreferenceVersionRecord)
            .where(PreferenceVersionRecord.user_id == user_id)
            .order_by(PreferenceVersionRecord.version_number)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_preference_from_record(record) for record in records]

    def _next_resume_version_number(self, user_id: UUID) -> int:
        statement = select(func.max(ResumeVersionRecord.version_number)).where(
            ResumeVersionRecord.user_id == user_id
        )
        current = _store_call(lambda: self._session.scalar(statement))
        return int(current or 0) + 1

    def _next_preference_version_number(self, user_id: UUID) -> int:
        statement = select(func.max(PreferenceVersionRecord.version_number)).where(
            PreferenceVersionRecord.user_id == user_id
        )
        current = _store_call(lambda: self._session.scalar(statement))
        return int(current or 0) + 1

    def _flush(self) -> None:
        try:
            self._session.flush()
        except SQLAlchemyError as error:
            raise_profile_store_error(error)
