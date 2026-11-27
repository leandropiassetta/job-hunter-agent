"""Identity and session lifecycle tests against PostgreSQL."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import Engine, text
from typer.testing import CliRunner

from job_hunter.application.identity import (
    IdentityService,
    RevokeExternalIdentityCommand,
    RevokeWebSessionCommand,
    SignInExternalIdentityCommand,
    hash_session_secret,
)
from job_hunter.application.identity_errors import IdentityAccessDeniedError
from job_hunter.cli import app
from job_hunter.infrastructure.database import SqlAlchemyIdentityUnitOfWorkFactory

pytestmark = pytest.mark.postgresql

_NOW = datetime(2026, 7, 30, 14, 0, tzinfo=UTC)
_ISSUER = "https://identity.example.test"
_SUBJECT = "postgres-fictitious-subject"
_USER_ID = "00000000-0000-4000-8000-000000000001"


def _service(engine: Engine) -> IdentityService:
    return IdentityService(SqlAlchemyIdentityUnitOfWorkFactory(engine))


def _command(
    *,
    at: datetime = _NOW,
    allow_registration: bool = False,
) -> SignInExternalIdentityCommand:
    return SignInExternalIdentityCommand(
        issuer=_ISSUER,
        subject=_SUBJECT,
        account_display_name="Pessoa PostgreSQL Ficticia" if allow_registration else None,
        authenticated_at=at,
        session_expires_at=at + timedelta(hours=8),
        allow_registration=allow_registration,
    )


def test_identity_session_and_revocation_survive_restart(
    postgresql_engine: Engine,
) -> None:
    issued = _service(postgresql_engine).sign_in(_command(allow_registration=True))
    raw_session_token = issued.raw_session_token.get_secret_value()
    raw_csrf_token = issued.raw_csrf_token.get_secret_value()

    with postgresql_engine.connect() as connection:
        stored = connection.execute(
            text(
                """
                SELECT token_sha256, csrf_sha256
                FROM identity_web_sessions
                WHERE session_id = :session_id
                """
            ),
            {"session_id": issued.session.session_id},
        ).one()

    assert stored.token_sha256 == hash_session_secret(raw_session_token)
    assert stored.csrf_sha256 == hash_session_secret(raw_csrf_token)
    assert stored.token_sha256 != raw_session_token
    assert stored.csrf_sha256 != raw_csrf_token

    restarted = _service(postgresql_engine)
    validated = restarted.validate_session(
        raw_session_token,
        checked_at=_NOW + timedelta(minutes=1),
    )
    assert validated is not None
    assert validated.user.user_id == issued.user.user_id

    restarted.revoke_session(
        RevokeWebSessionCommand(
            raw_session_token=issued.raw_session_token,
            revoked_at=_NOW + timedelta(minutes=2),
            actor="integration-test-user",
        )
    )
    assert (
        _service(postgresql_engine).validate_session(
            raw_session_token,
            checked_at=_NOW + timedelta(minutes=3),
        )
        is None
    )


def test_concurrent_first_sign_in_creates_one_user_and_two_sessions(
    postgresql_engine: Engine,
) -> None:
    barrier = Barrier(2)

    def sign_in() -> tuple[str, str]:
        barrier.wait()
        issued = _service(postgresql_engine).sign_in(_command(allow_registration=True))
        return str(issued.user.user_id), str(issued.session.session_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(sign_in)
        second_future = executor.submit(sign_in)
        first = first_future.result(timeout=10)
        second = second_future.result(timeout=10)

    assert first[0] == second[0]
    assert first[1] != second[1]
    with postgresql_engine.connect() as connection:
        counts = connection.execute(
            text(
                """
                SELECT
                    (SELECT count(*) FROM profile_users) AS users,
                    (SELECT count(*) FROM identity_external_bindings) AS identities,
                    (SELECT count(*) FROM identity_web_sessions) AS sessions
                """
            )
        ).one()
    assert tuple(counts) == (1, 1, 2)


def test_identity_revocation_invalidates_all_existing_sessions(
    postgresql_engine: Engine,
) -> None:
    first = _service(postgresql_engine).sign_in(_command(allow_registration=True))
    second = _service(postgresql_engine).sign_in(_command(at=_NOW + timedelta(minutes=1)))

    _service(postgresql_engine).revoke_identity(
        RevokeExternalIdentityCommand(
            identity_id=first.identity.identity_id,
            revoked_at=_NOW + timedelta(minutes=2),
            actor="integration-test-administrator",
        )
    )

    for raw_token in (
        first.raw_session_token.get_secret_value(),
        second.raw_session_token.get_secret_value(),
    ):
        assert (
            _service(postgresql_engine).validate_session(
                raw_token,
                checked_at=_NOW + timedelta(minutes=3),
            )
            is None
        )
    with pytest.raises(IdentityAccessDeniedError, match="revoked"):
        _service(postgresql_engine).sign_in(_command(at=_NOW + timedelta(minutes=4)))


def test_administrative_cli_imports_profile_and_binds_identity_without_registration(
    postgresql_engine: Engine,
    tmp_path: Path,
) -> None:
    database_url = os.environ["JOB_HUNTER_TEST_DATABASE_URL"]
    subject_path = tmp_path / "subject.txt"
    subject_path.write_text(f"{_SUBJECT}\n", encoding="utf-8")
    runner = CliRunner()

    imported = runner.invoke(
        app,
        [
            "import-profile",
            "--actor",
            "fictitious-release-operator",
            "--profile",
            "config/profile_import.example.toml",
            "--allowed-root",
            "config",
        ],
        env={"JOB_HUNTER_DATABASE_URL": database_url},
    )
    bound = runner.invoke(
        app,
        [
            "bind-oidc-identity",
            "--user-id",
            _USER_ID,
            "--issuer",
            _ISSUER,
            "--actor",
            "fictitious-release-operator",
            "--subject-file",
            str(subject_path),
            "--allowed-root",
            str(tmp_path),
        ],
        env={"JOB_HUNTER_DATABASE_URL": database_url},
    )
    repeated = runner.invoke(
        app,
        [
            "bind-oidc-identity",
            "--user-id",
            _USER_ID,
            "--issuer",
            _ISSUER,
            "--actor",
            "fictitious-release-operator",
            "--subject-file",
            str(subject_path),
            "--allowed-root",
            str(tmp_path),
        ],
        env={"JOB_HUNTER_DATABASE_URL": database_url},
    )

    assert imported.exit_code == 0, imported.output
    assert bound.exit_code == 0, bound.output
    assert repeated.exit_code == 0, repeated.output
    assert _SUBJECT not in bound.output
    assert "oidc_identity_binding_confirmed" in bound.output
    with postgresql_engine.connect() as connection:
        stored = connection.execute(
            text(
                """
                SELECT count(*), min(created_by)
                FROM identity_external_bindings
                WHERE user_id = :user_id
                """
            ),
            {"user_id": _USER_ID},
        ).one()
    assert tuple(stored) == (1, "fictitious-release-operator")
