"""Identity lifecycle tests against permanent in-memory adapters."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from job_hunter.application.identity import (
    BindExternalIdentityCommand,
    IdentityService,
    RevokeExternalIdentityCommand,
    RevokeWebSessionCommand,
    SignInExternalIdentityCommand,
    hash_session_secret,
)
from job_hunter.application.identity_errors import (
    IdentityAccessDeniedError,
    IdentityConflictError,
    IdentityNotFoundError,
)
from job_hunter.domain.profile import User
from job_hunter.infrastructure.identity_memory_uow import (
    InMemoryIdentityUnitOfWorkFactory,
)

_NOW = datetime(2026, 7, 30, 12, 0, tzinfo=UTC)
_ISSUER = "https://identity.example.test"
_SUBJECT = "fictitious-provider-subject"
_USER_ID = UUID("00000000-0000-4000-8000-000000000801")


def _service() -> tuple[IdentityService, InMemoryIdentityUnitOfWorkFactory]:
    factory = InMemoryIdentityUnitOfWorkFactory()
    return IdentityService(factory), factory


def _sign_in(
    service: IdentityService,
    *,
    allow_registration: bool = False,
    at: datetime = _NOW,
) -> SignInExternalIdentityCommand:
    return SignInExternalIdentityCommand(
        issuer=_ISSUER,
        subject=_SUBJECT,
        account_display_name="Pessoa de Teste" if allow_registration else None,
        authenticated_at=at,
        session_expires_at=at + timedelta(hours=8),
        allow_registration=allow_registration,
    )


def test_unknown_identity_requires_explicit_registration_policy() -> None:
    service, _ = _service()

    with pytest.raises(IdentityNotFoundError, match="not registered"):
        service.sign_in(_sign_in(service))


def test_registration_atomically_creates_user_binding_and_hashed_session() -> None:
    service, factory = _service()

    issued = service.sign_in(_sign_in(service, allow_registration=True))

    assert issued.registered_user
    assert issued.user.display_name == "Pessoa de Teste"
    assert issued.identity.user_id == issued.user.user_id
    assert issued.session.user_id == issued.user.user_id
    raw_session_token = issued.raw_session_token.get_secret_value()
    raw_csrf_token = issued.raw_csrf_token.get_secret_value()
    assert issued.session.token_sha256 == hash_session_secret(raw_session_token)
    assert issued.session.csrf_sha256 == hash_session_secret(raw_csrf_token)
    assert raw_session_token not in issued.session.model_dump_json()
    assert raw_csrf_token not in issued.session.model_dump_json()
    assert raw_session_token not in repr(issued)
    assert raw_csrf_token not in repr(issued)
    assert factory.profiles.get_user(issued.user.user_id) == issued.user

    validated = service.validate_session(
        raw_session_token,
        checked_at=_NOW + timedelta(minutes=1),
    )
    assert validated is not None
    assert validated.user == issued.user


def test_registration_name_is_required_only_when_identity_is_new() -> None:
    service, _ = _service()
    missing_name = _sign_in(service, allow_registration=True).model_copy(
        update={"account_display_name": None}
    )

    with pytest.raises(IdentityAccessDeniedError, match="provider-supplied"):
        service.sign_in(missing_name)

    service.sign_in(_sign_in(service, allow_registration=True))
    repeated = service.sign_in(
        missing_name.model_copy(
            update={
                "authenticated_at": _NOW + timedelta(minutes=1),
                "session_expires_at": _NOW + timedelta(hours=8, minutes=1),
            }
        )
    )
    assert not repeated.registered_user


def test_existing_user_can_be_bound_without_linking_by_email() -> None:
    service, factory = _service()
    factory.profiles.save_user(
        User(
            user_id=_USER_ID,
            display_name="Conta Existente",
            created_at=_NOW,
            updated_at=_NOW,
        )
    )

    binding = service.bind_identity(
        BindExternalIdentityCommand(
            user_id=_USER_ID,
            issuer=_ISSUER,
            subject=_SUBJECT,
            recorded_at=_NOW,
            actor="test-administrator",
        )
    )
    repeated = service.bind_identity(
        BindExternalIdentityCommand(
            user_id=_USER_ID,
            issuer=_ISSUER,
            subject=_SUBJECT,
            recorded_at=_NOW,
            actor="another-actor",
        )
    )
    issued = service.sign_in(_sign_in(service, at=_NOW + timedelta(minutes=1)))

    assert repeated == binding
    assert not issued.registered_user
    assert issued.user.user_id == _USER_ID


def test_external_identity_cannot_be_rebound_to_another_user() -> None:
    service, factory = _service()
    for user_id in (_USER_ID, UUID("00000000-0000-4000-8000-000000000802")):
        factory.profiles.save_user(
            User(
                user_id=user_id,
                display_name=f"Conta {user_id}",
                created_at=_NOW,
                updated_at=_NOW,
            )
        )
    service.bind_identity(
        BindExternalIdentityCommand(
            user_id=_USER_ID,
            issuer=_ISSUER,
            subject=_SUBJECT,
            recorded_at=_NOW,
            actor="test-administrator",
        )
    )

    with pytest.raises(IdentityConflictError, match="another user"):
        service.bind_identity(
            BindExternalIdentityCommand(
                user_id=UUID("00000000-0000-4000-8000-000000000802"),
                issuer=_ISSUER,
                subject=_SUBJECT,
                recorded_at=_NOW,
                actor="test-administrator",
            )
        )


def test_session_and_identity_revocation_take_effect_immediately() -> None:
    service, _ = _service()
    issued = service.sign_in(_sign_in(service, allow_registration=True))
    revoked_session = service.revoke_session(
        RevokeWebSessionCommand(
            raw_session_token=issued.raw_session_token,
            revoked_at=_NOW + timedelta(minutes=1),
            actor="test-user",
        )
    )
    repeated_session = service.revoke_session(
        RevokeWebSessionCommand(
            raw_session_token=issued.raw_session_token,
            revoked_at=_NOW + timedelta(minutes=2),
            actor="another-test-user",
        )
    )
    assert repeated_session == revoked_session
    assert (
        service.validate_session(
            issued.raw_session_token.get_secret_value(),
            checked_at=_NOW + timedelta(minutes=2),
        )
        is None
    )

    second = service.sign_in(_sign_in(service, at=_NOW + timedelta(minutes=3)))
    revoked_identity = service.revoke_identity(
        RevokeExternalIdentityCommand(
            identity_id=second.identity.identity_id,
            revoked_at=_NOW + timedelta(minutes=4),
            actor="test-administrator",
        )
    )
    repeated_identity = service.revoke_identity(
        RevokeExternalIdentityCommand(
            identity_id=second.identity.identity_id,
            revoked_at=_NOW + timedelta(minutes=5),
            actor="another-test-administrator",
        )
    )
    assert repeated_identity == revoked_identity
    assert (
        service.validate_session(
            second.raw_session_token.get_secret_value(),
            checked_at=_NOW + timedelta(minutes=6),
        )
        is None
    )
    with pytest.raises(IdentityAccessDeniedError, match="revoked"):
        service.sign_in(_sign_in(service, at=_NOW + timedelta(minutes=7)))


def test_expired_session_is_rejected_without_deleting_its_history() -> None:
    service, factory = _service()
    issued = service.sign_in(_sign_in(service, allow_registration=True))

    assert (
        service.validate_session(
            issued.raw_session_token.get_secret_value(),
            checked_at=_NOW + timedelta(hours=8),
        )
        is None
    )
    assert factory.sessions.get_by_token_hash(issued.session.token_sha256) == issued.session
