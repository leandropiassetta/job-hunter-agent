"""Tests for the replaceable HTTP authentication boundary."""

from uuid import UUID

import pytest

from job_hunter.api.authentication import (
    AuthenticatedPrincipal,
    LocalBearerAuthenticator,
)

_USER_ID = UUID("00000000-0000-4000-8000-000000000701")
_TOKEN = "fictitious-local-auth-token-12345"


def test_local_bearer_authenticator_resolves_a_trusted_principal() -> None:
    authenticator = LocalBearerAuthenticator(user_id=_USER_ID, token=_TOKEN)

    principal = authenticator.authenticate(_TOKEN)

    assert principal == AuthenticatedPrincipal(
        user_id=_USER_ID,
        subject=f"local:{_USER_ID}",
        audit_actor="local-dashboard",
    )
    assert authenticator.authenticate("incorrect-fictitious-token") is None


def test_local_bearer_authenticator_rejects_weak_configuration() -> None:
    with pytest.raises(ValueError, match="at least 24"):
        LocalBearerAuthenticator(user_id=_USER_ID, token="too-short")


@pytest.mark.parametrize("field_name", ["subject", "audit_actor"])
def test_authenticated_principal_rejects_empty_identity_fields(field_name: str) -> None:
    subject = " " if field_name == "subject" else "test:subject"
    audit_actor = " " if field_name == "audit_actor" else "test-actor"

    with pytest.raises(ValueError, match=field_name):
        AuthenticatedPrincipal(
            user_id=_USER_ID,
            subject=subject,
            audit_actor=audit_actor,
        )


def test_authenticated_principal_rejects_control_characters_in_audit_fields() -> None:
    with pytest.raises(ValueError, match="control characters"):
        AuthenticatedPrincipal(
            user_id=_USER_ID,
            subject="test:subject",
            audit_actor="test-actor\nforged-entry",
        )
