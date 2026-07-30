"""Invariant tests for external identity bindings and web sessions."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from job_hunter.domain.identity import (
    ExternalIdentityBinding,
    WebSession,
    normalize_oidc_issuer,
)

_NOW = datetime(2026, 7, 30, 12, 0, tzinfo=UTC)
_HASH_A = "a" * 64
_HASH_B = "b" * 64


def test_oidc_issuer_is_https_and_has_no_credentials_or_query() -> None:
    assert normalize_oidc_issuer("https://identity.example.test/tenant/") == (
        "https://identity.example.test/tenant/"
    )

    for invalid in (
        "http://identity.example.test",
        "https://user:secret@identity.example.test",
        "https://identity.example.test?tenant=one",
        " https://identity.example.test",
        "not-a-url",
    ):
        with pytest.raises(ValueError, match="OIDC issuer"):
            normalize_oidc_issuer(invalid)


def test_revoked_identity_cannot_record_another_authentication() -> None:
    identity = ExternalIdentityBinding(
        user_id=uuid4(),
        issuer="https://identity.example.test",
        subject="fictitious-subject",
        created_at=_NOW,
        created_by="test-suite",
    )
    authenticated = identity.record_authentication(_NOW + timedelta(minutes=1))
    revoked = authenticated.revoke(
        revoked_at=_NOW + timedelta(minutes=2),
        actor="test-administrator",
    )

    assert revoked.revision == 2
    assert revoked.is_revoked
    with pytest.raises(ValueError, match="revoked identity"):
        revoked.record_authentication(_NOW + timedelta(minutes=3))


def test_web_session_has_absolute_expiration_and_explicit_revocation() -> None:
    session = WebSession(
        identity_id=uuid4(),
        user_id=uuid4(),
        token_sha256=_HASH_A,
        csrf_sha256=_HASH_B,
        created_at=_NOW,
        expires_at=_NOW + timedelta(hours=1),
    )

    assert session.is_active_at(_NOW)
    assert not session.is_active_at(_NOW + timedelta(hours=1))

    revoked = session.revoke(
        revoked_at=_NOW + timedelta(minutes=30),
        actor="test-user",
    )
    assert not revoked.is_active_at(_NOW + timedelta(minutes=31))


def test_web_session_rejects_raw_or_malformed_secret_values() -> None:
    with pytest.raises(ValidationError, match="token_sha256"):
        WebSession(
            identity_id=uuid4(),
            user_id=uuid4(),
            token_sha256="raw-session-secret",
            csrf_sha256=_HASH_B,
            created_at=_NOW,
            expires_at=_NOW + timedelta(hours=1),
        )
