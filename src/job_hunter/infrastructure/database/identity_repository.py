"""SQLAlchemy repositories for external identities and opaque sessions."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.identity_errors import (
    IdentityConcurrencyError,
    IdentityConflictError,
    IdentityDuplicateError,
    IdentityPersistenceError,
)
from job_hunter.domain.identity import (
    ExternalIdentityBinding,
    OidcAuthorizationAttempt,
    WebSession,
)
from job_hunter.infrastructure.database.errors import raise_identity_store_error
from job_hunter.infrastructure.database.identity_models import (
    ExternalIdentityBindingRecord,
    OidcAuthorizationAttemptRecord,
    WebSessionRecord,
)


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except SQLAlchemyError as error:
        raise_identity_store_error(error)


def _identity_from_record(
    record: ExternalIdentityBindingRecord,
) -> ExternalIdentityBinding:
    try:
        return ExternalIdentityBinding(
            identity_id=record.identity_id,
            user_id=record.user_id,
            issuer=record.issuer,
            subject=record.subject,
            created_at=record.created_at,
            created_by=record.created_by,
            last_authenticated_at=record.last_authenticated_at,
            revoked_at=record.revoked_at,
            revoked_by=record.revoked_by,
            revision=record.revision,
        )
    except (ValidationError, ValueError) as error:
        raise IdentityPersistenceError("stored external identity is invalid") from error


def _session_from_record(record: WebSessionRecord) -> WebSession:
    try:
        return WebSession(
            session_id=record.session_id,
            identity_id=record.identity_id,
            user_id=record.user_id,
            token_sha256=record.token_sha256,
            csrf_sha256=record.csrf_sha256,
            created_at=record.created_at,
            expires_at=record.expires_at,
            revoked_at=record.revoked_at,
            revoked_by=record.revoked_by,
        )
    except (ValidationError, ValueError) as error:
        raise IdentityPersistenceError("stored web session is invalid") from error


def _authorization_attempt_from_record(
    record: OidcAuthorizationAttemptRecord,
) -> OidcAuthorizationAttempt:
    try:
        return OidcAuthorizationAttempt(
            attempt_id=record.attempt_id,
            issuer=record.issuer,
            client_id=record.client_id,
            redirect_uri=record.redirect_uri,
            state_sha256=record.state_sha256,
            protected_secrets=record.protected_secrets,
            created_at=record.created_at,
            expires_at=record.expires_at,
            consumed_at=record.consumed_at,
        )
    except (ValidationError, ValueError) as error:
        raise IdentityPersistenceError("stored authorization attempt is invalid") from error


class SqlAlchemyExternalIdentityRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_issuer_subject(self, issuer: str, subject: str) -> None:
        identity = f"external-identity:{issuer}\x1f{subject}"
        statement = select(func.pg_advisory_xact_lock(func.hashtextextended(identity, 0)))
        _store_call(lambda: self._session.scalar(statement))

    def get_by_issuer_subject(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityBinding | None:
        statement = select(ExternalIdentityBindingRecord).where(
            ExternalIdentityBindingRecord.issuer == issuer,
            ExternalIdentityBindingRecord.subject == subject,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _identity_from_record(record) if record is not None else None

    def get_by_issuer_subject_for_update(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityBinding | None:
        statement = (
            select(ExternalIdentityBindingRecord)
            .where(
                ExternalIdentityBindingRecord.issuer == issuer,
                ExternalIdentityBindingRecord.subject == subject,
            )
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _identity_from_record(record) if record is not None else None

    def get_by_id(self, identity_id: UUID) -> ExternalIdentityBinding | None:
        record = _store_call(lambda: self._session.get(ExternalIdentityBindingRecord, identity_id))
        return _identity_from_record(record) if record is not None else None

    def get_by_id_for_update(
        self,
        identity_id: UUID,
    ) -> ExternalIdentityBinding | None:
        statement = (
            select(ExternalIdentityBindingRecord)
            .where(ExternalIdentityBindingRecord.identity_id == identity_id)
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _identity_from_record(record) if record is not None else None

    def save(self, identity: ExternalIdentityBinding) -> None:
        identity_owner_statement = select(ExternalIdentityBindingRecord.identity_id).where(
            ExternalIdentityBindingRecord.issuer == identity.issuer,
            ExternalIdentityBindingRecord.subject == identity.subject,
        )
        identity_owner = _store_call(lambda: self._session.scalar(identity_owner_statement))
        if identity_owner is not None and identity_owner != identity.identity_id:
            raise IdentityDuplicateError("external identity already exists")
        record = _store_call(
            lambda: self._session.get(
                ExternalIdentityBindingRecord,
                identity.identity_id,
            )
        )
        if record is None:
            if identity.revision != 0:
                raise IdentityConcurrencyError("new identity must start at revision zero")
            self._session.add(
                ExternalIdentityBindingRecord(
                    identity_id=identity.identity_id,
                    user_id=identity.user_id,
                    issuer=identity.issuer,
                    subject=identity.subject,
                    created_at=identity.created_at,
                    created_by=identity.created_by,
                    last_authenticated_at=identity.last_authenticated_at,
                    revoked_at=identity.revoked_at,
                    revoked_by=identity.revoked_by,
                    revision=identity.revision,
                )
            )
        else:
            current = _identity_from_record(record)
            if (
                current.user_id != identity.user_id
                or current.issuer != identity.issuer
                or current.subject != identity.subject
                or current.created_at != identity.created_at
                or current.created_by != identity.created_by
            ):
                raise IdentityConflictError("external identity ownership cannot change")
            if identity.revision != current.revision + 1:
                raise IdentityConcurrencyError("identity revision must advance exactly once")
            record.last_authenticated_at = identity.last_authenticated_at
            record.revoked_at = identity.revoked_at
            record.revoked_by = identity.revoked_by
            record.revision = identity.revision
        self._flush()

    def _flush(self) -> None:
        _store_call(self._session.flush)


class SqlAlchemyWebSessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_token_hash(self, token_sha256: str) -> WebSession | None:
        statement = select(WebSessionRecord).where(WebSessionRecord.token_sha256 == token_sha256)
        record = _store_call(lambda: self._session.scalar(statement))
        return _session_from_record(record) if record is not None else None

    def get_by_token_hash_for_update(self, token_sha256: str) -> WebSession | None:
        statement = (
            select(WebSessionRecord)
            .where(WebSessionRecord.token_sha256 == token_sha256)
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _session_from_record(record) if record is not None else None

    def save(self, session: WebSession) -> None:
        token_owner_statement = select(WebSessionRecord.session_id).where(
            WebSessionRecord.token_sha256 == session.token_sha256
        )
        token_owner = _store_call(lambda: self._session.scalar(token_owner_statement))
        if token_owner is not None and token_owner != session.session_id:
            raise IdentityDuplicateError("session token hash already exists")
        record = _store_call(lambda: self._session.get(WebSessionRecord, session.session_id))
        if record is None:
            self._session.add(
                WebSessionRecord(
                    session_id=session.session_id,
                    identity_id=session.identity_id,
                    user_id=session.user_id,
                    token_sha256=session.token_sha256,
                    csrf_sha256=session.csrf_sha256,
                    created_at=session.created_at,
                    expires_at=session.expires_at,
                    revoked_at=session.revoked_at,
                    revoked_by=session.revoked_by,
                )
            )
        else:
            current = _session_from_record(record)
            if (
                current.identity_id != session.identity_id
                or current.user_id != session.user_id
                or current.token_sha256 != session.token_sha256
                or current.csrf_sha256 != session.csrf_sha256
                or current.created_at != session.created_at
                or current.expires_at != session.expires_at
            ):
                raise IdentityConflictError("session identity and credentials cannot change")
            if current.revoked_at is not None and session != current:
                raise IdentityConflictError("revoked session cannot change")
            record.revoked_at = session.revoked_at
            record.revoked_by = session.revoked_by
        self._flush()

    def _flush(self) -> None:
        _store_call(self._session.flush)


class SqlAlchemyOidcAuthorizationAttemptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_state_hash_for_update(
        self,
        state_sha256: str,
    ) -> OidcAuthorizationAttempt | None:
        statement = (
            select(OidcAuthorizationAttemptRecord)
            .where(OidcAuthorizationAttemptRecord.state_sha256 == state_sha256)
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _authorization_attempt_from_record(record) if record is not None else None

    def save(self, attempt: OidcAuthorizationAttempt) -> None:
        state_owner_statement = select(OidcAuthorizationAttemptRecord.attempt_id).where(
            OidcAuthorizationAttemptRecord.state_sha256 == attempt.state_sha256
        )
        state_owner = _store_call(lambda: self._session.scalar(state_owner_statement))
        if state_owner is not None and state_owner != attempt.attempt_id:
            raise IdentityDuplicateError("authorization state hash already exists")
        record = _store_call(
            lambda: self._session.get(OidcAuthorizationAttemptRecord, attempt.attempt_id)
        )
        if record is None:
            self._session.add(
                OidcAuthorizationAttemptRecord(
                    attempt_id=attempt.attempt_id,
                    issuer=attempt.issuer,
                    client_id=attempt.client_id,
                    redirect_uri=attempt.redirect_uri,
                    state_sha256=attempt.state_sha256,
                    protected_secrets=attempt.protected_secrets,
                    created_at=attempt.created_at,
                    expires_at=attempt.expires_at,
                    consumed_at=attempt.consumed_at,
                )
            )
        else:
            current = _authorization_attempt_from_record(record)
            immutable_fields = (
                "issuer",
                "client_id",
                "redirect_uri",
                "state_sha256",
                "protected_secrets",
                "created_at",
                "expires_at",
            )
            if any(
                getattr(current, field) != getattr(attempt, field) for field in immutable_fields
            ):
                raise IdentityConflictError("authorization attempt context cannot change")
            if current.consumed_at is not None and attempt != current:
                raise IdentityConflictError("consumed authorization attempt cannot change")
            record.consumed_at = attempt.consumed_at
        _store_call(self._session.flush)
