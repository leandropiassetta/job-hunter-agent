"""Canonical external identity bindings and opaque web sessions."""

from __future__ import annotations

from typing import Self
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.models import DomainModel, NonEmptyString


def normalize_oidc_issuer(value: str) -> str:
    if value != value.strip():
        raise ValueError("OIDC issuer must not contain surrounding whitespace")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.hostname is None:
        raise ValueError("OIDC issuer must be an absolute HTTPS URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("OIDC issuer must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("OIDC issuer must not contain query parameters or fragments")
    return value


def validate_oidc_subject(value: str) -> str:
    if value != value.strip():
        raise ValueError("OIDC subject must not contain surrounding whitespace")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError("OIDC subject must not contain control characters")
    return value


class ImmutableIdentityModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class ExternalIdentityBinding(ImmutableIdentityModel):
    identity_id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    issuer: str = Field(min_length=1, max_length=512)
    subject: str = Field(min_length=1, max_length=512)
    created_at: AwareDatetime
    created_by: NonEmptyString = Field(max_length=256)
    last_authenticated_at: AwareDatetime | None = None
    revoked_at: AwareDatetime | None = None
    revoked_by: NonEmptyString | None = Field(default=None, max_length=256)
    revision: int = Field(default=0, ge=0)

    @field_validator("issuer")
    @classmethod
    def valid_issuer(cls, value: str) -> str:
        return normalize_oidc_issuer(value)

    @field_validator("subject")
    @classmethod
    def valid_subject(cls, value: str) -> str:
        return validate_oidc_subject(value)

    @model_validator(mode="after")
    def valid_lifecycle(self) -> Self:
        if self.last_authenticated_at is not None and self.last_authenticated_at < self.created_at:
            raise ValueError("identity authentication cannot precede creation")
        if self.revoked_at is not None and self.revoked_at < self.created_at:
            raise ValueError("identity revocation cannot precede creation")
        if (self.revoked_at is None) != (self.revoked_by is None):
            raise ValueError("identity revocation time and actor must be recorded together")
        return self

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    def record_authentication(self, authenticated_at: AwareDatetime) -> ExternalIdentityBinding:
        if self.is_revoked:
            raise ValueError("revoked identity cannot authenticate")
        reference = self.last_authenticated_at or self.created_at
        if authenticated_at < reference:
            raise ValueError("identity authentication time cannot move backwards")
        return self.model_copy(
            update={
                "last_authenticated_at": authenticated_at,
                "revision": self.revision + 1,
            }
        )

    def revoke(
        self,
        *,
        revoked_at: AwareDatetime,
        actor: NonEmptyString,
    ) -> ExternalIdentityBinding:
        if self.is_revoked:
            return self
        reference = self.last_authenticated_at or self.created_at
        if revoked_at < reference:
            raise ValueError("identity revocation cannot precede its latest authentication")
        return self.model_copy(
            update={
                "revoked_at": revoked_at,
                "revoked_by": actor,
                "revision": self.revision + 1,
            }
        )


class WebSession(ImmutableIdentityModel):
    session_id: UUID = Field(default_factory=uuid4)
    identity_id: UUID
    user_id: UUID
    token_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    csrf_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    created_at: AwareDatetime
    expires_at: AwareDatetime
    revoked_at: AwareDatetime | None = None
    revoked_by: NonEmptyString | None = Field(default=None, max_length=256)

    @model_validator(mode="after")
    def valid_lifecycle(self) -> Self:
        if self.expires_at <= self.created_at:
            raise ValueError("session expiration must follow creation")
        if self.revoked_at is not None and self.revoked_at < self.created_at:
            raise ValueError("session revocation cannot precede creation")
        if (self.revoked_at is None) != (self.revoked_by is None):
            raise ValueError("session revocation time and actor must be recorded together")
        return self

    def is_active_at(self, checked_at: AwareDatetime) -> bool:
        return self.revoked_at is None and self.created_at <= checked_at < self.expires_at

    def revoke(
        self,
        *,
        revoked_at: AwareDatetime,
        actor: NonEmptyString,
    ) -> WebSession:
        if self.revoked_at is not None:
            return self
        if revoked_at < self.created_at:
            raise ValueError("session revocation cannot precede creation")
        return self.model_copy(
            update={
                "revoked_at": revoked_at,
                "revoked_by": actor,
            }
        )
