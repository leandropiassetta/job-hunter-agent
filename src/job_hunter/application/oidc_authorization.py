"""Single-use server-side OIDC state and PKCE lifecycle."""

from __future__ import annotations

import hashlib
import secrets
from typing import Protocol

from pydantic import AwareDatetime, ConfigDict, Field, SecretStr

from job_hunter.application.identity_errors import InvalidOidcAuthorizationError
from job_hunter.application.identity_uow import IdentityUnitOfWorkFactory
from job_hunter.domain.identity import OidcAuthorizationAttempt, normalize_oidc_issuer
from job_hunter.domain.models import DomainModel


def hash_authorization_state(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class OidcAuthorizationSecrets(DomainModel):
    model_config = ConfigDict(frozen=True)

    nonce: SecretStr = Field(min_length=32, max_length=256)
    code_verifier: SecretStr = Field(min_length=43, max_length=128)


class OidcSecretProtector(Protocol):
    def protect(self, secrets: OidcAuthorizationSecrets) -> str: ...

    def reveal(self, protected: str) -> OidcAuthorizationSecrets: ...


class StartOidcAuthorizationCommand(DomainModel):
    model_config = ConfigDict(frozen=True)

    issuer: str
    client_id: str = Field(min_length=1, max_length=256)
    redirect_uri: str = Field(min_length=1, max_length=2048)
    created_at: AwareDatetime
    expires_at: AwareDatetime


class StartedOidcAuthorization(DomainModel):
    model_config = ConfigDict(frozen=True)

    attempt: OidcAuthorizationAttempt
    state: SecretStr
    secrets: OidcAuthorizationSecrets


class ConsumeOidcAuthorizationCommand(DomainModel):
    model_config = ConfigDict(frozen=True)

    state: SecretStr = Field(min_length=32, max_length=256)
    expected_issuer: str
    expected_client_id: str = Field(min_length=1, max_length=256)
    expected_redirect_uri: str = Field(min_length=1, max_length=2048)
    consumed_at: AwareDatetime


class ConsumedOidcAuthorization(DomainModel):
    model_config = ConfigDict(frozen=True)

    attempt: OidcAuthorizationAttempt
    secrets: OidcAuthorizationSecrets


class OidcAuthorizationService:
    def __init__(
        self,
        unit_of_work_factory: IdentityUnitOfWorkFactory,
        protector: OidcSecretProtector,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._protector = protector

    def start(self, command: StartOidcAuthorizationCommand) -> StartedOidcAuthorization:
        state = secrets.token_urlsafe(32)
        authorization_secrets = OidcAuthorizationSecrets(
            nonce=SecretStr(secrets.token_urlsafe(32)),
            code_verifier=SecretStr(secrets.token_urlsafe(64)),
        )
        attempt = OidcAuthorizationAttempt(
            issuer=normalize_oidc_issuer(command.issuer),
            client_id=command.client_id,
            redirect_uri=command.redirect_uri,
            state_sha256=hash_authorization_state(state),
            protected_secrets=self._protector.protect(authorization_secrets),
            created_at=command.created_at,
            expires_at=command.expires_at,
        )
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.authorization_attempts.save(attempt)
            unit_of_work.commit()
        return StartedOidcAuthorization(
            attempt=attempt,
            state=SecretStr(state),
            secrets=authorization_secrets,
        )

    def consume(
        self,
        command: ConsumeOidcAuthorizationCommand,
    ) -> ConsumedOidcAuthorization:
        state_hash = hash_authorization_state(command.state.get_secret_value())
        with self._unit_of_work_factory() as unit_of_work:
            attempt = unit_of_work.authorization_attempts.get_by_state_hash_for_update(state_hash)
            if attempt is None:
                raise InvalidOidcAuthorizationError("authorization state is invalid")
            if (
                attempt.issuer != normalize_oidc_issuer(command.expected_issuer)
                or attempt.client_id != command.expected_client_id
                or attempt.redirect_uri != command.expected_redirect_uri
            ):
                raise InvalidOidcAuthorizationError("authorization context does not match")
            try:
                consumed = attempt.consume(command.consumed_at)
            except ValueError as error:
                raise InvalidOidcAuthorizationError(str(error)) from error
            unit_of_work.authorization_attempts.save(consumed)
            unit_of_work.commit()
        try:
            revealed = self._protector.reveal(consumed.protected_secrets)
        except ValueError as error:
            raise InvalidOidcAuthorizationError("authorization secrets are unavailable") from error
        return ConsumedOidcAuthorization(attempt=consumed, secrets=revealed)
