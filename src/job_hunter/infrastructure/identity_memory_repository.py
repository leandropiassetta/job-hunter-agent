"""In-memory identity and web-session repository adapters."""

from __future__ import annotations

from copy import deepcopy
from uuid import UUID

from job_hunter.application.identity_errors import (
    IdentityConcurrencyError,
    IdentityConflictError,
    IdentityDuplicateError,
)
from job_hunter.domain.identity import (
    ExternalIdentityBinding,
    OidcAuthorizationAttempt,
    WebSession,
)


class InMemoryExternalIdentityRepository:
    def __init__(self) -> None:
        self._identities: dict[UUID, ExternalIdentityBinding] = {}
        self._ids_by_external_key: dict[tuple[str, str], UUID] = {}

    def lock_issuer_subject(self, issuer: str, subject: str) -> None:
        return None

    def get_by_issuer_subject(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityBinding | None:
        identity_id = self._ids_by_external_key.get((issuer, subject))
        return self.get_by_id(identity_id) if identity_id is not None else None

    def get_by_issuer_subject_for_update(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityBinding | None:
        return self.get_by_issuer_subject(issuer, subject)

    def get_by_id(self, identity_id: UUID) -> ExternalIdentityBinding | None:
        identity = self._identities.get(identity_id)
        return identity.model_copy(deep=True) if identity is not None else None

    def get_by_id_for_update(
        self,
        identity_id: UUID,
    ) -> ExternalIdentityBinding | None:
        return self.get_by_id(identity_id)

    def save(self, identity: ExternalIdentityBinding) -> None:
        external_key = (identity.issuer, identity.subject)
        key_owner = self._ids_by_external_key.get(external_key)
        if key_owner is not None and key_owner != identity.identity_id:
            raise IdentityDuplicateError("external identity already exists")
        existing = self._identities.get(identity.identity_id)
        if existing is None:
            if identity.revision != 0:
                raise IdentityConcurrencyError("new identity must start at revision zero")
        else:
            if (
                existing.user_id != identity.user_id
                or existing.issuer != identity.issuer
                or existing.subject != identity.subject
                or existing.created_at != identity.created_at
                or existing.created_by != identity.created_by
            ):
                raise IdentityConflictError("external identity ownership cannot change")
            if identity.revision != existing.revision + 1:
                raise IdentityConcurrencyError("identity revision must advance exactly once")
        self._identities[identity.identity_id] = identity.model_copy(deep=True)
        self._ids_by_external_key[external_key] = identity.identity_id

    def _clone(self) -> InMemoryExternalIdentityRepository:
        clone = InMemoryExternalIdentityRepository()
        clone._identities = deepcopy(self._identities)
        clone._ids_by_external_key = deepcopy(self._ids_by_external_key)
        return clone

    def _replace_from(self, source: InMemoryExternalIdentityRepository) -> None:
        self._identities = deepcopy(source._identities)
        self._ids_by_external_key = deepcopy(source._ids_by_external_key)


class InMemoryWebSessionRepository:
    def __init__(self) -> None:
        self._sessions: dict[UUID, WebSession] = {}
        self._ids_by_token_hash: dict[str, UUID] = {}

    def get_by_token_hash(self, token_sha256: str) -> WebSession | None:
        session_id = self._ids_by_token_hash.get(token_sha256)
        if session_id is None:
            return None
        session = self._sessions.get(session_id)
        return session.model_copy(deep=True) if session is not None else None

    def get_by_token_hash_for_update(self, token_sha256: str) -> WebSession | None:
        return self.get_by_token_hash(token_sha256)

    def save(self, session: WebSession) -> None:
        token_owner = self._ids_by_token_hash.get(session.token_sha256)
        if token_owner is not None and token_owner != session.session_id:
            raise IdentityDuplicateError("session token hash already exists")
        existing = self._sessions.get(session.session_id)
        if existing is not None:
            if (
                existing.identity_id != session.identity_id
                or existing.user_id != session.user_id
                or existing.token_sha256 != session.token_sha256
                or existing.csrf_sha256 != session.csrf_sha256
                or existing.created_at != session.created_at
                or existing.expires_at != session.expires_at
            ):
                raise IdentityConflictError("session identity and credentials cannot change")
            if existing.revoked_at is not None and session != existing:
                raise IdentityConflictError("revoked session cannot change")
        self._sessions[session.session_id] = session.model_copy(deep=True)
        self._ids_by_token_hash[session.token_sha256] = session.session_id

    def _clone(self) -> InMemoryWebSessionRepository:
        clone = InMemoryWebSessionRepository()
        clone._sessions = deepcopy(self._sessions)
        clone._ids_by_token_hash = deepcopy(self._ids_by_token_hash)
        return clone

    def _replace_from(self, source: InMemoryWebSessionRepository) -> None:
        self._sessions = deepcopy(source._sessions)
        self._ids_by_token_hash = deepcopy(source._ids_by_token_hash)


class InMemoryOidcAuthorizationAttemptRepository:
    def __init__(self) -> None:
        self._attempts: dict[UUID, OidcAuthorizationAttempt] = {}
        self._ids_by_state_hash: dict[str, UUID] = {}

    def get_by_state_hash_for_update(
        self,
        state_sha256: str,
    ) -> OidcAuthorizationAttempt | None:
        attempt_id = self._ids_by_state_hash.get(state_sha256)
        if attempt_id is None:
            return None
        attempt = self._attempts.get(attempt_id)
        return attempt.model_copy(deep=True) if attempt is not None else None

    def save(self, attempt: OidcAuthorizationAttempt) -> None:
        state_owner = self._ids_by_state_hash.get(attempt.state_sha256)
        if state_owner is not None and state_owner != attempt.attempt_id:
            raise IdentityDuplicateError("authorization state hash already exists")
        existing = self._attempts.get(attempt.attempt_id)
        if existing is not None:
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
                getattr(existing, field) != getattr(attempt, field) for field in immutable_fields
            ):
                raise IdentityConflictError("authorization attempt context cannot change")
            if existing.consumed_at is not None and attempt != existing:
                raise IdentityConflictError("consumed authorization attempt cannot change")
        self._attempts[attempt.attempt_id] = attempt.model_copy(deep=True)
        self._ids_by_state_hash[attempt.state_sha256] = attempt.attempt_id

    def _clone(self) -> InMemoryOidcAuthorizationAttemptRepository:
        clone = InMemoryOidcAuthorizationAttemptRepository()
        clone._attempts = deepcopy(self._attempts)
        clone._ids_by_state_hash = deepcopy(self._ids_by_state_hash)
        return clone

    def _replace_from(self, source: InMemoryOidcAuthorizationAttemptRepository) -> None:
        self._attempts = deepcopy(source._attempts)
        self._ids_by_state_hash = deepcopy(source._ids_by_state_hash)
