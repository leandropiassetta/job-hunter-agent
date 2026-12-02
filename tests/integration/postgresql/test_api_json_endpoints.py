"""JSON profile and pasted-job endpoints used by the SPA, against PostgreSQL."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine

from job_hunter.api import create_app
from job_hunter.api.authentication import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    AuthenticatedPrincipal,
)
from job_hunter.api.settings import ApiSettings, AuthenticationMode
from job_hunter.application.identity import (
    IdentityService,
    SignInExternalIdentityCommand,
)
from job_hunter.infrastructure.database import SqlAlchemyIdentityUnitOfWorkFactory
from job_hunter.infrastructure.local_profile_import import MAX_LOCAL_PROFILE_BYTES

pytestmark = pytest.mark.postgresql

_USER_ID = UUID("00000000-0000-4000-8000-000000000001")
_SECOND_USER_ID = UUID("00000000-0000-4000-8000-000000000002")
_TOKEN = "fictitious-local-test-token-12345"
_SECOND_TOKEN = "fictitious-second-test-token-1234"
_ORIGIN = "https://jobs.example.test"


class _TwoUsers:
    def authenticate(self, credential: str) -> AuthenticatedPrincipal | None:
        return {
            _TOKEN: AuthenticatedPrincipal(
                user_id=_USER_ID, subject="test:first", audit_actor="test:first"
            ),
            _SECOND_TOKEN: AuthenticatedPrincipal(
                user_id=_SECOND_USER_ID, subject="test:second", audit_actor="test:second"
            ),
        }.get(credential)


def _local_settings() -> ApiSettings:
    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://injected-test-engine"),
        local_user_id=_USER_ID,
        local_api_token=SecretStr(_TOKEN),
        rules_path=Path("config/business_rules.example.toml"),
    )


def _oidc_settings() -> ApiSettings:
    from cryptography.fernet import Fernet

    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://injected-test-engine"),
        authentication_mode=AuthenticationMode.OIDC,
        rules_path=Path("config/business_rules.example.toml"),
        public_base_url=_ORIGIN,
        oidc_issuer="https://identity.example.test",
        oidc_metadata_url="https://identity.example.test/.well-known/openid-configuration",
        oidc_allowed_hosts=("identity.example.test",),
        oidc_client_id="job-hunter-test",
        oidc_client_secret=SecretStr("fictitious-client-secret"),
        oidc_transaction_key=SecretStr(Fernet.generate_key().decode("ascii")),
        oidc_allow_registration=True,
    )


def _auth(token: str = _TOKEN) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _profile(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "display_name": "Pessoa Ficticia",
        "resume": {
            "candidate_name": "Pessoa Ficticia",
            "location": {"country_code": "BR", "state_code": "SP", "city": "Cidade Exemplo"},
            "professional_summary": "Backend ficticio com Python e PostgreSQL.",
            "normalized_text": "Experiencia ficticia com Python, APIs e PostgreSQL.",
            "experiences": [
                {
                    "experience_id": "fictional-1",
                    "employer": "Empresa Ficticia",
                    "role": "Backend Engineer",
                    "started_at": {"year": 2021, "month": 1},
                    "current": True,
                    "skills": ["Python", "PostgreSQL"],
                }
            ],
            "skills": [
                {
                    "skill": "Python",
                    "evidence_type": "professional",
                    "professionally_validated": True,
                },
                {"skill": "PostgreSQL", "evidence_type": "professional"},
            ],
        },
        "preferences": {
            "remote_brazil": True,
            "accepted_seniorities": ["mid", "senior"],
            "role_targets": [{"role": "Backend Engineer", "priority": "high"}],
            "technology_targets": [{"technology": "Python"}],
        },
    }
    payload.update(overrides)
    return payload


def _job(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "original_url": "https://jobs.example.test/fictional-backend",
        "job": {
            "availability": "open",
            "title": "Backend Engineer",
            "company": "Empresa Ficticia",
            "country_code": "BR",
            "work_mode": "remote",
            "seniority": "mid",
            "job_language": "pt-BR",
            "description": "Vaga ficticia de backend com Python e PostgreSQL.",
            "requirements": ["Python", "PostgreSQL", "APIs REST"],
        },
    }
    payload.update(overrides)
    return payload


def test_profile_and_pasted_job_flow_is_idempotent_and_private(
    postgresql_engine: Engine,
) -> None:
    app = create_app(_local_settings(), engine=postgresql_engine, authenticator=_TwoUsers())
    with TestClient(app) as client:
        missing = client.get("/api/v1/profile", headers=_auth())
        saved = client.put("/api/v1/profile", headers=_auth(), json=_profile())
        repeated = client.put("/api/v1/profile", headers=_auth(), json=_profile())
        read = client.get("/api/v1/profile", headers=_auth())
        renamed = client.put(
            "/api/v1/profile",
            headers=_auth(),
            json=_profile(display_name="Outro Nome Ficticio"),
        )
        foreign_body = client.put(
            "/api/v1/profile",
            headers=_auth(),
            json={**_profile(), "user_id": str(_SECOND_USER_ID)},
        )
        second_missing = client.get("/api/v1/profile", headers=_auth(_SECOND_TOKEN))

        job = client.post("/api/v1/opportunities/manual", headers=_auth(), json=_job())
        same_job = client.post("/api/v1/opportunities/manual", headers=_auth(), json=_job())
        changed_job = client.post(
            "/api/v1/opportunities/manual",
            headers=_auth(),
            json=_job(original_url="https://jobs.example.test/fictional-backend-2"),
        )
        opportunity_id = job.json()["opportunity_id"]
        evaluation = client.post(
            f"/api/v1/opportunities/{opportunity_id}/evaluate", headers=_auth(), json={}
        )
        detail = client.get(f"/api/v1/opportunities/{opportunity_id}", headers=_auth())
        first_page = client.get("/api/v1/opportunities", headers=_auth())

        client.put(
            "/api/v1/profile",
            headers=_auth(_SECOND_TOKEN),
            json=_profile(display_name="Segunda Pessoa Ficticia"),
        )
        second_job = client.post(
            "/api/v1/opportunities/manual", headers=_auth(_SECOND_TOKEN), json=_job()
        )
        second_reads_first = client.get(
            f"/api/v1/opportunities/{opportunity_id}", headers=_auth(_SECOND_TOKEN)
        )
        second_page = client.get("/api/v1/opportunities", headers=_auth(_SECOND_TOKEN))

    assert missing.status_code == 404
    assert saved.status_code == 200, saved.text
    assert saved.json()["resume_created"] and saved.json()["preference_created"]
    assert repeated.status_code == 200
    assert not repeated.json()["resume_created"]
    assert not repeated.json()["preference_created"]
    assert repeated.json()["resume_version"] == saved.json()["resume_version"]
    assert read.status_code == 200, read.text
    body = read.json()
    assert body["user_id"] == str(_USER_ID)
    assert body["display_name"] == "Pessoa Ficticia"
    assert body["resume"]["skills"][0]["skill"] == "Python"
    assert body["preferences"]["accepted_seniorities"] == ["mid", "senior"]
    assert renamed.status_code == 200, renamed.text
    assert not renamed.json()["resume_created"]
    assert foreign_body.status_code == 422
    assert second_missing.status_code == 404

    assert job.status_code == 200, job.text
    assert job.json()["created"]
    assert same_job.status_code == 200
    assert not same_job.json()["created"]
    assert same_job.json()["opportunity_id"] == opportunity_id
    assert changed_job.json()["created"]
    assert changed_job.json()["opportunity_id"] != opportunity_id
    assert evaluation.status_code == 200, evaluation.text
    assert detail.json()["opportunity"]["overall_score"] > 0
    assert detail.json()["strengths"]
    assert detail.json()["interview_potential_heuristic"] is None
    assert len(first_page.json()["items"]) == 2

    assert second_job.json()["created"]
    assert second_job.json()["opportunity_id"] != opportunity_id
    assert second_reads_first.status_code == 404
    assert [item["opportunity_id"] for item in second_page.json()["items"]] == [
        second_job.json()["opportunity_id"]
    ]


def test_oidc_session_profile_uses_the_account_name_and_requires_origin_and_csrf(
    postgresql_engine: Engine,
) -> None:
    authenticated_at = datetime.now(UTC) - timedelta(minutes=1)
    identities = IdentityService(SqlAlchemyIdentityUnitOfWorkFactory(postgresql_engine))
    issued = identities.sign_in(
        SignInExternalIdentityCommand(
            issuer="https://identity.example.test",
            subject="json-profile-fictitious-subject",
            account_display_name="Pessoa OIDC Ficticia",
            authenticated_at=authenticated_at,
            session_expires_at=authenticated_at + timedelta(hours=8),
            allow_registration=True,
        )
    )
    csrf = issued.raw_csrf_token.get_secret_value()
    app = create_app(_oidc_settings(), engine=postgresql_engine)
    with TestClient(app, base_url=_ORIGIN) as client:
        client.cookies.set(SESSION_COOKIE_NAME, issued.raw_session_token.get_secret_value())
        client.cookies.set(CSRF_COOKIE_NAME, csrf)
        before = client.get("/api/v1/profile")
        no_origin = client.put("/api/v1/profile", headers={"X-CSRF-Token": csrf}, json=_profile())
        wrong_origin = client.put(
            "/api/v1/profile",
            headers={"Origin": "https://attacker.example.test", "X-CSRF-Token": csrf},
            json=_profile(),
        )
        wrong_csrf = client.put(
            "/api/v1/profile",
            headers={"Origin": _ORIGIN, "X-CSRF-Token": "fictitious-wrong-csrf-token"},
            json=_profile(),
        )
        saved = client.put(
            "/api/v1/profile",
            headers={"Origin": _ORIGIN, "X-CSRF-Token": csrf},
            json=_profile(display_name="Nome Diferente Ficticio"),
        )
        after = client.get("/api/v1/profile")
        repeated = client.put(
            "/api/v1/profile",
            headers={"Origin": _ORIGIN, "X-CSRF-Token": csrf},
            json=_profile(display_name="Nome Diferente Ficticio"),
        )
        job_without_csrf = client.post(
            "/api/v1/opportunities/manual", headers={"Origin": _ORIGIN}, json=_job()
        )

    assert before.status_code == 404
    assert no_origin.status_code == 403
    assert wrong_origin.status_code == 403
    assert wrong_csrf.status_code == 403
    assert saved.status_code == 200, saved.text
    assert after.status_code == 200
    assert after.json()["user_id"] == str(issued.user.user_id)
    assert after.json()["display_name"] == "Pessoa OIDC Ficticia"
    assert not repeated.json()["resume_created"]
    assert job_without_csrf.status_code == 403


def _chunks(content: bytes, size: int = 64 * 1024) -> Iterator[bytes]:
    for start in range(0, len(content), size):
        yield content[start : start + size]


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/api/v1/profile/import", "application/toml"),
        ("/api/v1/opportunities/import", "application/toml"),
        ("/api/v1/opportunities/manual", "application/json"),
    ],
)
def test_import_bodies_above_the_limit_are_rejected_before_parsing(
    postgresql_engine: Engine,
    path: str,
    content_type: str,
) -> None:
    oversized = b" " * (MAX_LOCAL_PROFILE_BYTES + 1)
    at_limit = b" " * MAX_LOCAL_PROFILE_BYTES
    headers = {**_auth(), "Content-Type": content_type}
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        declared = client.post(path, headers=headers, content=oversized)
        chunked = client.post(path, headers=headers, content=_chunks(oversized))
        limit = client.post(path, headers=headers, content=at_limit)

    assert declared.status_code == 413
    assert chunked.status_code == 413
    assert limit.status_code not in {413, 500}


def test_profile_put_body_above_the_limit_is_rejected(postgresql_engine: Engine) -> None:
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        response = client.put(
            "/api/v1/profile",
            headers={**_auth(), "Content-Type": "application/json"},
            content=_chunks(b" " * (MAX_LOCAL_PROFILE_BYTES + 1)),
        )

    assert response.status_code == 413


def test_spa_is_served_with_external_assets_only(postgresql_engine: Engine) -> None:
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        page = client.get("/")
        script = client.get("/assets/app.js")
        style = client.get("/assets/app.css")

    assert page.status_code == 200
    assert '<script type="module" crossorigin src="/assets/app.js"></script>' in page.text
    assert "<style" not in page.text
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert style.status_code == 200
    assert page.headers["content-security-policy"].startswith(
        "default-src 'self'; script-src 'self'; style-src 'self';"
    )
