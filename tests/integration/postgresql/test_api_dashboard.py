"""End-to-end local API and dashboard tests against PostgreSQL."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine

from job_hunter.api import create_app
from job_hunter.api.authentication import AuthenticatedPrincipal
from job_hunter.api.settings import ApiSettings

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
        database_url="postgresql+psycopg://injected-test-engine",
        local_user_id=_USER_ID,
        local_api_token=SecretStr(_TOKEN),
        rules_path=Path("config/business_rules.example.toml"),
    )


def _headers(**extra: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_TOKEN}", **extra}


def test_local_api_requires_token_and_serves_hardened_dashboard(
    postgresql_engine: Engine,
) -> None:
    with TestClient(create_app(_settings(), engine=postgresql_engine)) as client:
        unauthorized = client.get("/api/v1/session")
        dashboard = client.get("/")

    assert unauthorized.status_code == 401
    assert dashboard.status_code == 200
    assert "Job Hunter" in dashboard.text
    assert dashboard.headers["cache-control"] == "no-store"
    assert dashboard.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in dashboard.headers["content-security-policy"]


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
