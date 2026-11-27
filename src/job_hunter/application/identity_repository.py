"""Repository ports for external identities and opaque web sessions."""

from typing import Protocol
from uuid import UUID

from job_hunter.domain.identity import (
    ExternalIdentityBinding,
    OidcAuthorizationAttempt,
    WebSession,
)


class ExternalIdentityRepository(Protocol):
    def lock_issuer_subject(self, issuer: str, subject: str) -> None: ...

    def get_by_issuer_subject(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityBinding | None: ...

    def get_by_issuer_subject_for_update(
        self,
        issuer: str,
        subject: str,
    ) -> ExternalIdentityBinding | None: ...

    def get_by_id(self, identity_id: UUID) -> ExternalIdentityBinding | None: ...

    def get_by_id_for_update(
        self,
        identity_id: UUID,
    ) -> ExternalIdentityBinding | None: ...

    def save(self, identity: ExternalIdentityBinding) -> None: ...


class WebSessionRepository(Protocol):
    def get_by_token_hash(self, token_sha256: str) -> WebSession | None: ...

    def get_by_token_hash_for_update(self, token_sha256: str) -> WebSession | None: ...

    def save(self, session: WebSession) -> None: ...


class OidcAuthorizationAttemptRepository(Protocol):
    def get_by_state_hash_for_update(
        self,
        state_sha256: str,
    ) -> OidcAuthorizationAttempt | None: ...

    def save(self, attempt: OidcAuthorizationAttempt) -> None: ...
