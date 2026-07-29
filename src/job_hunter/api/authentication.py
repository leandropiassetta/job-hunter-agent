"""Authentication boundary used by the HTTP adapter."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Trusted identity resolved from a verified credential."""

    user_id: UUID
    subject: str
    audit_actor: str

    def __post_init__(self) -> None:
        for field_name, value in (
            ("subject", self.subject),
            ("audit_actor", self.audit_actor),
        ):
            if not value.strip():
                raise ValueError(f"{field_name} must not be empty")
            if len(value) > 256:
                raise ValueError(f"{field_name} must not exceed 256 characters")
            if any(ord(character) < 32 or ord(character) == 127 for character in value):
                raise ValueError(f"{field_name} must not contain control characters")


class BearerAuthenticator(Protocol):
    """Resolve an opaque bearer credential to an internal principal."""

    def authenticate(self, credential: str) -> AuthenticatedPrincipal | None: ...


class LocalBearerAuthenticator:
    """Single-user loopback adapter retained for local development."""

    def __init__(self, *, user_id: UUID, token: str) -> None:
        if len(token) < 24:
            raise ValueError("local bearer token must contain at least 24 characters")
        self._token = token
        self._principal = AuthenticatedPrincipal(
            user_id=user_id,
            subject=f"local:{user_id}",
            audit_actor="local-dashboard",
        )

    def authenticate(self, credential: str) -> AuthenticatedPrincipal | None:
        if not secrets.compare_digest(credential, self._token):
            return None
        return self._principal
