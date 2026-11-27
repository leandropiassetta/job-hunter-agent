"""Tests for short-lived, single-use OIDC authorization state."""

from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from job_hunter.application.identity_errors import InvalidOidcAuthorizationError
from job_hunter.application.oidc_authorization import (
    ConsumeOidcAuthorizationCommand,
    OidcAuthorizationService,
    StartOidcAuthorizationCommand,
)
from job_hunter.infrastructure.identity_memory_uow import InMemoryIdentityUnitOfWorkFactory
from job_hunter.infrastructure.oidc_secret_protector import FernetOidcSecretProtector

_NOW = datetime(2026, 9, 22, 12, tzinfo=UTC)
_ISSUER = "https://identity.example.test"
_CLIENT_ID = "job-hunter-test"
_REDIRECT_URI = "https://app.example.test/auth/callback"


def _service() -> OidcAuthorizationService:
    return OidcAuthorizationService(
        InMemoryIdentityUnitOfWorkFactory(),
        FernetOidcSecretProtector(SecretStr(Fernet.generate_key().decode("ascii"))),
    )


def test_authorization_attempt_keeps_only_hash_and_encrypted_secrets() -> None:
    service = _service()
    started = service.start(
        StartOidcAuthorizationCommand(
            issuer=_ISSUER,
            client_id=_CLIENT_ID,
            redirect_uri=_REDIRECT_URI,
            created_at=_NOW,
            expires_at=_NOW + timedelta(minutes=5),
        )
    )

    assert started.state.get_secret_value() not in started.attempt.state_sha256
    assert started.secrets.nonce.get_secret_value() not in started.attempt.protected_secrets
    assert started.secrets.code_verifier.get_secret_value() not in started.attempt.protected_secrets

    consumed = service.consume(
        ConsumeOidcAuthorizationCommand(
            state=started.state,
            expected_issuer=_ISSUER,
            expected_client_id=_CLIENT_ID,
            expected_redirect_uri=_REDIRECT_URI,
            consumed_at=_NOW + timedelta(seconds=10),
        )
    )

    assert consumed.attempt.consumed_at == _NOW + timedelta(seconds=10)
    assert consumed.secrets == started.secrets


def test_authorization_attempt_rejects_replay_and_context_changes() -> None:
    service = _service()
    started = service.start(
        StartOidcAuthorizationCommand(
            issuer=_ISSUER,
            client_id=_CLIENT_ID,
            redirect_uri=_REDIRECT_URI,
            created_at=_NOW,
            expires_at=_NOW + timedelta(minutes=5),
        )
    )
    valid = ConsumeOidcAuthorizationCommand(
        state=started.state,
        expected_issuer=_ISSUER,
        expected_client_id=_CLIENT_ID,
        expected_redirect_uri=_REDIRECT_URI,
        consumed_at=_NOW + timedelta(seconds=1),
    )

    with pytest.raises(InvalidOidcAuthorizationError, match="context"):
        service.consume(valid.model_copy(update={"expected_client_id": "another-client"}))

    service.consume(valid)
    with pytest.raises(InvalidOidcAuthorizationError, match="already consumed"):
        service.consume(valid.model_copy(update={"consumed_at": _NOW + timedelta(seconds=2)}))


def test_authorization_attempt_rejects_expired_or_unknown_state() -> None:
    service = _service()
    started = service.start(
        StartOidcAuthorizationCommand(
            issuer=_ISSUER,
            client_id=_CLIENT_ID,
            redirect_uri=_REDIRECT_URI,
            created_at=_NOW,
            expires_at=_NOW + timedelta(minutes=5),
        )
    )
    command = ConsumeOidcAuthorizationCommand(
        state=started.state,
        expected_issuer=_ISSUER,
        expected_client_id=_CLIENT_ID,
        expected_redirect_uri=_REDIRECT_URI,
        consumed_at=_NOW + timedelta(minutes=5),
    )

    with pytest.raises(InvalidOidcAuthorizationError, match="expired"):
        service.consume(command)
    with pytest.raises(InvalidOidcAuthorizationError, match="invalid"):
        service.consume(
            command.model_copy(
                update={
                    "state": SecretStr("fictitious-unknown-state-value-123456789"),
                    "consumed_at": _NOW + timedelta(seconds=1),
                }
            )
        )
