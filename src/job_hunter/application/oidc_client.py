"""Port for a verified OpenID Connect authorization-code exchange."""

from __future__ import annotations

from typing import Protocol

from pydantic import ConfigDict, Field, SecretStr

from job_hunter.domain.models import DomainModel, NonEmptyString


class OidcClientError(Exception):
    """The provider response could not be obtained or verified."""


class VerifiedOidcIdentity(DomainModel):
    model_config = ConfigDict(frozen=True)

    issuer: str = Field(min_length=1, max_length=512)
    subject: str = Field(min_length=1, max_length=512)
    display_name: NonEmptyString | None = Field(default=None, max_length=256)


class OidcClient(Protocol):
    async def create_authorization_url(
        self,
        *,
        state: SecretStr,
        nonce: SecretStr,
        code_verifier: SecretStr,
    ) -> str: ...

    async def exchange_code(
        self,
        *,
        code: SecretStr,
        state: SecretStr,
        nonce: SecretStr,
        code_verifier: SecretStr,
    ) -> VerifiedOidcIdentity: ...
