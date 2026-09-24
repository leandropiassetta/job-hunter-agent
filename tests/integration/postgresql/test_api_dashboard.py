"""End-to-end local API and dashboard tests against PostgreSQL."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine

from job_hunter.api import create_app
from job_hunter.api.authentication import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    AuthenticatedPrincipal,
    PersistentSessionAuthenticator,
)
from job_hunter.api.settings import ApiSettings, AuthenticationMode
from job_hunter.application.identity import (
    IdentityService,
    SignInExternalIdentityCommand,
)
from job_hunter.application.oidc_client import VerifiedOidcIdentity
from job_hunter.infrastructure.database import SqlAlchemyIdentityUnitOfWorkFactory

pytestmark = pytest.mark.postgresql

_USER_ID = UUID("00000000-0000-4000-8000-000000000001")
_SECOND_USER_ID = UUID("00000000-0000-4000-8000-000000000002")
_TOKEN = "fictitious-local-test-token-12345"
_SECOND_TOKEN = "fictitious-second-test-token-1234"


class _MultiTenantTestAuthenticator:
    def __init__(self) -> None:
        self._principals = {
            _TOKEN: AuthenticatedPrincipal(
                user_id=_USER_ID,
                subject="test:first-user",
                audit_actor="test-dashboard:first-user",
            ),
            _SECOND_TOKEN: AuthenticatedPrincipal(
                user_id=_SECOND_USER_ID,
                subject="test:second-user",
                audit_actor="test-dashboard:second-user",
            ),
        }

    def authenticate(self, credential: str) -> AuthenticatedPrincipal | None:
        return self._principals.get(credential)


def _settings() -> ApiSettings:
    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://injected-test-engine"),
        local_user_id=_USER_ID,
        local_api_token=SecretStr(_TOKEN),
        rules_path=Path("config/business_rules.example.toml"),
    )


def _headers(**extra: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_TOKEN}", **extra}


class _FakeOidcProvider:
    def __init__(self) -> None:
        self.started_state: str | None = None
        self.started_nonce: str | None = None
        self.started_verifier: str | None = None
        self.exchange_count = 0

    async def create_authorization_url(
        self,
        *,
        state: SecretStr,
        nonce: SecretStr,
        code_verifier: SecretStr,
    ) -> str:
        self.started_state = state.get_secret_value()
        self.started_nonce = nonce.get_secret_value()
        self.started_verifier = code_verifier.get_secret_value()
        return "https://identity.example.test/authorize?" + urlencode({"state": self.started_state})

    async def exchange_code(
        self,
        *,
        code: SecretStr,
        state: SecretStr,
        nonce: SecretStr,
        code_verifier: SecretStr,
    ) -> VerifiedOidcIdentity:
        assert code.get_secret_value() == "fictitious-authorization-code"
        assert state.get_secret_value() == self.started_state
        assert nonce.get_secret_value() == self.started_nonce
        assert code_verifier.get_secret_value() == self.started_verifier
        self.exchange_count += 1
        return VerifiedOidcIdentity(
            issuer="https://identity.example.test",
            subject="fictitious-browser-subject",
            display_name="Pessoa OIDC Ficticia",
        )


def _oidc_settings() -> ApiSettings:
    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://injected-test-engine"),
        authentication_mode=AuthenticationMode.OIDC,
        rules_path=Path("config/business_rules.example.toml"),
        public_base_url="https://jobs.example.test",
        oidc_issuer="https://identity.example.test",
        oidc_metadata_url="https://identity.example.test/.well-known/openid-configuration",
        oidc_allowed_hosts=("identity.example.test",),
        oidc_client_id="job-hunter-test",
        oidc_client_secret=SecretStr("fictitious-client-secret"),
        oidc_transaction_key=SecretStr(Fernet.generate_key().decode("ascii")),
        oidc_allow_registration=True,
    )


def test_local_api_requires_token_and_serves_hardened_dashboard(
    postgresql_engine: Engine,
) -> None:
    with TestClient(create_app(_settings(), engine=postgresql_engine)) as client:
        health = client.get("/api/health")
        readiness = client.get("/api/ready")
        unauthorized = client.get("/api/v1/session")
        dashboard = client.get("/")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert readiness.status_code == 200
    assert readiness.json() == {"status": "ready"}
    assert unauthorized.status_code == 401
    assert dashboard.status_code == 200
    assert "Job Hunter" in dashboard.text
    assert dashboard.headers["cache-control"] == "no-store"
    assert dashboard.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in dashboard.headers["content-security-policy"]


def test_oidc_browser_flow_uses_single_use_state_and_secure_server_session(
    postgresql_engine: Engine,
) -> None:
    provider = _FakeOidcProvider()
    with TestClient(
        create_app(
            _oidc_settings(),
            engine=postgresql_engine,
            oidc_client=provider,
        ),
        base_url="https://jobs.example.test",
    ) as client:
        config = client.get("/api/v1/auth/config")
        login = client.get("/auth/login", follow_redirects=False)
        state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
        callback = client.get(
            "/auth/callback",
            params={"state": state, "code": "fictitious-authorization-code"},
            follow_redirects=False,
        )
        set_cookies = callback.headers.get_list("set-cookie")
        authenticated = client.get("/api/v1/session")
        replay = client.get(
            "/auth/callback",
            params={"state": state, "code": "fictitious-authorization-code"},
            follow_redirects=False,
        )
        csrf_token = client.cookies.get(CSRF_COOKIE_NAME)
        assert csrf_token is not None
        logout = client.post(
            "/api/v1/auth/logout",
            headers={
                "Origin": "https://jobs.example.test",
                "X-CSRF-Token": csrf_token,
            },
        )
        after_logout = client.get("/api/v1/session")

    assert config.json() == {"mode": "oidc"}
    assert login.status_code == 303
    assert callback.status_code == 303
    assert callback.headers["location"] == "/"
    assert any(
        value.startswith(f"{SESSION_COOKIE_NAME}=")
        and "HttpOnly" in value
        and "Secure" in value
        and "SameSite=lax" in value
        for value in set_cookies
    )
    assert any(
        value.startswith(f"{CSRF_COOKIE_NAME}=")
        and "HttpOnly" not in value
        and "Secure" in value
        and "SameSite=lax" in value
        for value in set_cookies
    )
    assert authenticated.status_code == 200
    assert authenticated.json()["display_name"] == "Pessoa OIDC Ficticia"
    assert replay.status_code == 422
    assert provider.exchange_count == 1
    assert logout.status_code == 204
    assert after_logout.status_code == 401


def test_private_profile_job_matching_and_manual_state_survive_restart(
    postgresql_engine: Engine,
) -> None:
    profile_document = Path("config/profile_import.example.toml").read_bytes()
    job_document = Path("config/manual_job_import.example.toml").read_bytes()

    with TestClient(create_app(_settings(), engine=postgresql_engine)) as client:
        profile = client.post(
            "/api/v1/profile/import",
            headers=_headers(
                **{
                    "Content-Type": "application/toml",
                    "X-Source-Name": "../../fictitious-profile.toml",
                }
            ),
            content=profile_document,
        )
        job = client.post(
            "/api/v1/opportunities/import",
            headers=_headers(
                **{
                    "Content-Type": "application/toml",
                    "X-Source-Name": "fictitious-job.toml",
                }
            ),
            content=job_document,
        )

        assert profile.status_code == 200, profile.text
        assert profile.json()["resume_version"] == 1
        assert job.status_code == 200, job.text
        opportunity_id = job.json()["opportunity_id"]
        source_posting_id = job.json()["source_posting_id"]

        page = client.get("/api/v1/opportunities", headers=_headers())
        assert page.status_code == 200, page.text
        assert len(page.json()["items"]) == 1
        assert page.json()["items"][0]["overall_score"] is None
        assert page.json()["items"][0]["decision"] == "new"

        evaluation = client.post(
            f"/api/v1/opportunities/{opportunity_id}/evaluate",
            headers=_headers(),
            json={},
        )
        assert evaluation.status_code == 200, evaluation.text
        assert evaluation.json()["score"] > 0

        decision = client.put(
            f"/api/v1/opportunities/{opportunity_id}/decision",
            headers=_headers(),
            json={
                "decision": "interested",
                "expected_revision": 0,
            },
        )
        assert decision.status_code == 200, decision.text
        assert decision.json()["revision"] == 1
        stale_decision = client.put(
            f"/api/v1/opportunities/{opportunity_id}/decision",
            headers=_headers(),
            json={
                "decision": "ignored",
                "expected_revision": 0,
            },
        )
        assert stale_decision.status_code == 409, stale_decision.text

        application = client.post(
            f"/api/v1/opportunities/{opportunity_id}/applications/manual",
            headers=_headers(),
            json={
                "source_posting_id": source_posting_id,
                "applied_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
                "note": "Registro inteiramente ficticio.",
            },
        )
        assert application.status_code == 200, application.text

    with TestClient(create_app(_settings(), engine=postgresql_engine)) as restarted:
        detail = restarted.get(
            f"/api/v1/opportunities/{opportunity_id}",
            headers=_headers(),
        )
        filtered = restarted.get(
            "/api/v1/opportunities?decision=interested",
            headers=_headers(),
        )

    assert detail.status_code == 200, detail.text
    payload = detail.json()
    assert payload["opportunity"]["decision"] == "interested"
    assert payload["opportunity"]["applied"]
    assert payload["opportunity"]["overall_score"] > 0
    assert payload["score_reasons"]
    assert payload["applications"][0]["source_id"] == "manual-entry"
    assert len(filtered.json()["items"]) == 1


def test_import_cannot_select_another_local_user(
    postgresql_engine: Engine,
) -> None:
    profile_document = Path("config/profile_import.example.toml").read_text(encoding="utf-8")
    foreign_document = profile_document.replace(
        str(_USER_ID),
        "00000000-0000-4000-8000-000000000999",
    )

    with TestClient(create_app(_settings(), engine=postgresql_engine)) as client:
        response = client.post(
            "/api/v1/profile/import",
            headers=_headers(**{"Content-Type": "application/toml"}),
            content=foreign_document.encode(),
        )

    assert response.status_code == 403


def test_authenticated_principal_cannot_enumerate_or_change_another_tenant(
    postgresql_engine: Engine,
) -> None:
    first_profile = Path("config/profile_import.example.toml").read_text(encoding="utf-8")
    second_profile = first_profile.replace(str(_USER_ID), str(_SECOND_USER_ID))
    first_job = Path("config/manual_job_import.example.toml").read_text(encoding="utf-8")
    second_job = (
        first_job.replace(str(_USER_ID), str(_SECOND_USER_ID))
        .replace(
            'idempotency_key = "fictional-job-001"',
            'idempotency_key = "fictional-job-tenant-002"',
        )
        .replace(
            'title = "Pessoa Desenvolvedora de Software"',
            'title = "Backend Engineer Ficticio Tenant 2"',
        )
    )

    with TestClient(
        create_app(
            _settings(),
            engine=postgresql_engine,
            authenticator=_MultiTenantTestAuthenticator(),
        )
    ) as client:
        first_profile_response = client.post(
            "/api/v1/profile/import",
            headers={
                "Authorization": f"Bearer {_TOKEN}",
                "Content-Type": "application/toml",
            },
            content=first_profile.encode(),
        )
        second_profile_response = client.post(
            "/api/v1/profile/import",
            headers={
                "Authorization": f"Bearer {_SECOND_TOKEN}",
                "Content-Type": "application/toml",
            },
            content=second_profile.encode(),
        )
        first_job_response = client.post(
            "/api/v1/opportunities/import",
            headers={
                "Authorization": f"Bearer {_TOKEN}",
                "Content-Type": "application/toml",
            },
            content=first_job.encode(),
        )
        second_job_response = client.post(
            "/api/v1/opportunities/import",
            headers={
                "Authorization": f"Bearer {_SECOND_TOKEN}",
                "Content-Type": "application/toml",
            },
            content=second_job.encode(),
        )

        assert first_profile_response.status_code == 200, first_profile_response.text
        assert second_profile_response.status_code == 200, second_profile_response.text
        assert first_job_response.status_code == 200, first_job_response.text
        assert second_job_response.status_code == 200, second_job_response.text
        first_opportunity_id = first_job_response.json()["opportunity_id"]

        first_page = client.get(
            "/api/v1/opportunities",
            headers={"Authorization": f"Bearer {_TOKEN}"},
        )
        second_page = client.get(
            "/api/v1/opportunities",
            headers={"Authorization": f"Bearer {_SECOND_TOKEN}"},
        )
        foreign_detail = client.get(
            f"/api/v1/opportunities/{first_opportunity_id}",
            headers={"Authorization": f"Bearer {_SECOND_TOKEN}"},
        )
        foreign_change = client.put(
            f"/api/v1/opportunities/{first_opportunity_id}/decision",
            headers={"Authorization": f"Bearer {_SECOND_TOKEN}"},
            json={"decision": "interested", "expected_revision": 0},
        )

    assert [item["title"] for item in first_page.json()["items"]] == [
        "Pessoa Desenvolvedora de Software"
    ]
    assert [item["title"] for item in second_page.json()["items"]] == [
        "Backend Engineer Ficticio Tenant 2"
    ]
    assert foreign_detail.status_code == 404
    assert foreign_change.status_code == 404


def test_persistent_session_authentication_requires_csrf_for_mutations(
    postgresql_engine: Engine,
) -> None:
    authenticated_at = datetime.now(UTC) - timedelta(minutes=1)
    identities = IdentityService(SqlAlchemyIdentityUnitOfWorkFactory(postgresql_engine))
    issued = identities.sign_in(
        SignInExternalIdentityCommand(
            issuer="https://identity.example.test",
            subject="api-session-fictitious-subject",
            account_display_name="Pessoa Ficticia",
            authenticated_at=authenticated_at,
            session_expires_at=authenticated_at + timedelta(hours=8),
            allow_registration=True,
        )
    )
    profile_document = (
        Path("config/profile_import.example.toml")
        .read_text(encoding="utf-8")
        .replace(str(_USER_ID), str(issued.user.user_id))
        .encode()
    )

    with TestClient(
        create_app(
            _settings(),
            engine=postgresql_engine,
            session_authenticator=PersistentSessionAuthenticator(identities),
        ),
        base_url="https://testserver",
    ) as client:
        raw_session_token = issued.raw_session_token.get_secret_value()
        raw_csrf_token = issued.raw_csrf_token.get_secret_value()
        client.cookies.set(SESSION_COOKIE_NAME, raw_session_token)
        client.cookies.set(CSRF_COOKIE_NAME, raw_csrf_token)
        read_before_profile = client.get("/api/v1/session")
        missing_csrf = client.post(
            "/api/v1/profile/import",
            headers={"Content-Type": "application/toml"},
            content=profile_document,
        )
        wrong_csrf = client.post(
            "/api/v1/profile/import",
            headers={
                "Content-Type": "application/toml",
                "X-CSRF-Token": "fictitious-but-incorrect-csrf-token",
            },
            content=profile_document,
        )
        imported = client.post(
            "/api/v1/profile/import",
            headers={
                "Content-Type": "application/toml",
                "X-CSRF-Token": raw_csrf_token,
            },
            content=profile_document,
        )
        client.cookies.delete(SESSION_COOKIE_NAME)
        client.cookies.delete(CSRF_COOKIE_NAME)
        bearer_is_disabled = client.get(
            "/api/v1/session",
            headers={"Authorization": f"Bearer {_TOKEN}"},
        )

    assert read_before_profile.status_code == 200
    assert read_before_profile.json()["user_id"] == str(issued.user.user_id)
    assert read_before_profile.json()["active_resume_version"] is None
    assert missing_csrf.status_code == 403
    assert wrong_csrf.status_code == 403
    assert imported.status_code == 200, imported.text
    assert bearer_is_disabled.status_code == 401


def test_dashboard_cursor_keeps_unevaluated_opportunities_visible(
    postgresql_engine: Engine,
) -> None:
    profile_document = Path("config/profile_import.example.toml").read_bytes()
    first_job = Path("config/manual_job_import.example.toml").read_text(encoding="utf-8")
    second_job = first_job.replace(
        'idempotency_key = "fictional-job-001"',
        'idempotency_key = "fictional-job-002"',
    ).replace(
        'title = "Pessoa Desenvolvedora de Software"',
        'title = "Software Engineer Ficticio"',
    )

    with TestClient(create_app(_settings(), engine=postgresql_engine)) as client:
        profile = client.post(
            "/api/v1/profile/import",
            headers=_headers(**{"Content-Type": "application/toml"}),
            content=profile_document,
        )
        first = client.post(
            "/api/v1/opportunities/import",
            headers=_headers(**{"Content-Type": "application/toml"}),
            content=first_job.encode(),
        )
        second = client.post(
            "/api/v1/opportunities/import",
            headers=_headers(**{"Content-Type": "application/toml"}),
            content=second_job.encode(),
        )
        assert profile.status_code == first.status_code == second.status_code == 200
        evaluated_id = first.json()["opportunity_id"]
        evaluation = client.post(
            f"/api/v1/opportunities/{evaluated_id}/evaluate",
            headers=_headers(),
            json={},
        )
        assert evaluation.status_code == 200, evaluation.text

        first_page = client.get(
            "/api/v1/opportunities?limit=1",
            headers=_headers(),
        )
        first_payload = first_page.json()
        second_page = client.get(
            "/api/v1/opportunities",
            headers=_headers(),
            params={"limit": 1, "cursor": first_payload["next_cursor"]},
        )
        invalid_cursor = client.get(
            "/api/v1/opportunities?cursor=not-a-cursor",
            headers=_headers(),
        )

    assert first_payload["items"][0]["opportunity_id"] == evaluated_id
    assert first_payload["next_cursor"]
    assert len(second_page.json()["items"]) == 1
    assert second_page.json()["items"][0]["overall_score"] is None
    assert invalid_cursor.status_code == 400
