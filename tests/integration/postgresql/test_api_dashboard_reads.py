"""22C read-only dashboard reads against PostgreSQL: counts, filters, sources, groups."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import Engine, text

from job_hunter.api import create_app
from job_hunter.api.authentication import AuthenticatedPrincipal
from job_hunter.api.settings import ApiSettings
from job_hunter.application.catalog import CatalogService, ImportPublicJobCommand
from job_hunter.config.loader import load_business_rules
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import JobAvailability, SourceAccessMethod
from job_hunter.infrastructure.database import SqlAlchemyCatalogUnitOfWorkFactory

pytestmark = pytest.mark.postgresql

_FIRST = UUID("00000000-0000-4000-8000-000000000001")
_SECOND = UUID("00000000-0000-4000-8000-000000000002")
_FIRST_TOKEN = "fictitious-local-test-token-12345"
_SECOND_TOKEN = "fictitious-second-test-token-1234"
_RULES = Path("config/business_rules.example.toml")


class _Authenticator:
    def __init__(self) -> None:
        self._principals = {
            _FIRST_TOKEN: AuthenticatedPrincipal(
                user_id=_FIRST, subject="test:first", audit_actor="test-22c:first"
            ),
            _SECOND_TOKEN: AuthenticatedPrincipal(
                user_id=_SECOND, subject="test:second", audit_actor="test-22c:second"
            ),
        }

    def authenticate(self, credential: str) -> AuthenticatedPrincipal | None:
        return self._principals.get(credential)


def _settings() -> ApiSettings:
    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://injected-test-engine"),
        local_user_id=_FIRST,
        local_api_token=SecretStr(_FIRST_TOKEN),
        rules_path=_RULES,
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@contextmanager
def _client(engine: Engine) -> Iterator[TestClient]:
    application = create_app(_settings(), engine=engine, authenticator=_Authenticator())
    with TestClient(application) as client:
        yield client


def _import_profile(client: TestClient, user_id: UUID, token: str) -> None:
    document = Path("config/profile_import.example.toml").read_text(encoding="utf-8")
    response = client.post(
        "/api/v1/profile/import",
        headers={**_auth(token), "Content-Type": "application/toml"},
        content=document.replace(str(_FIRST), str(user_id)).encode(),
    )
    assert response.status_code == 200, response.text


def _import_private_job(client: TestClient, user_id: UUID, token: str, key: str) -> dict[str, Any]:
    document = (
        Path("config/manual_job_import.example.toml")
        .read_text(encoding="utf-8")
        .replace(str(_FIRST), str(user_id))
        .replace('idempotency_key = "fictional-job-001"', f'idempotency_key = "{key}"')
        .replace(
            'title = "Pessoa Desenvolvedora de Software"',
            f'title = "Vaga Ficticia {key}"',
        )
    )
    response = client.post(
        "/api/v1/opportunities/import",
        headers={**_auth(token), "Content-Type": "application/toml"},
        content=document.encode(),
    )
    assert response.status_code == 200, response.text
    payload: dict[str, Any] = response.json()
    return payload


def _import_shared_job(
    engine: Engine, discovered_at: datetime, original_id: str
) -> tuple[str, str]:
    result = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)).import_public_job(
        ImportPublicJobCommand(
            source_id="greenhouse-empresa-ficticia",
            original_id=original_id,
            recorded_at=discovered_at,
            original_url=AnyHttpUrl(f"https://jobs.example.test/jobs/{original_id}"),
            source_reference="https://boards-api.greenhouse.io/fictitious",
            payload_sha256=original_id[-1] * 64,
            artifact_sha256="d" * 64,
            ingestion_method=SourceAccessMethod.OFFICIAL_API,
            adapter_version="greenhouse-job-board-1",
            schema_version="1",
            content=SourcePostingContent(
                availability=JobAvailability.OPEN,
                title=f"Backend Engineer Compartilhada Ficticia {original_id}",
                company="Empresa Ficticia",
                description="Descricao publica inteiramente ficticia.",
            ),
        )
    )
    return str(result.opportunity.opportunity_id), str(result.posting.source_posting_id)


def _set_recommendation(engine: Engine, user_id: UUID, opportunity_id: str, value: str) -> None:
    """Explicit state preparation: the scorer's own output is not the subject here."""
    with engine.begin() as connection:
        updated = connection.execute(
            text(
                "UPDATE matching_evaluations SET recommendation = :value "
                "WHERE evaluation_id = (SELECT current_evaluation_id "
                "FROM matching_user_job_matches "
                "WHERE user_id = :user_id AND opportunity_id = :opportunity_id)"
            ),
            {"value": value, "user_id": user_id, "opportunity_id": opportunity_id},
        )
        assert updated.rowcount == 1


def _evaluate(client: TestClient, token: str, opportunity_id: str) -> str:
    response = client.post(
        f"/api/v1/opportunities/{opportunity_id}/evaluate", headers=_auth(token), json={}
    )
    assert response.status_code == 200, response.text
    return str(response.json()["recommendation"])


def _apply(client: TestClient, token: str, opportunity_id: str, posting_id: str) -> None:
    response = client.post(
        f"/api/v1/opportunities/{opportunity_id}/applications/manual",
        headers=_auth(token),
        json={
            "source_posting_id": posting_id,
            "applied_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        },
    )
    assert response.status_code == 200, response.text


def _ids(client: TestClient, token: str, **params: str) -> list[str]:
    response = client.get("/api/v1/opportunities", headers=_auth(token), params=params)
    assert response.status_code == 200, response.text
    return [item["opportunity_id"] for item in response.json()["items"]]


def _overview(client: TestClient, token: str, **params: str) -> dict[str, Any]:
    response = client.get("/api/v1/overview", headers=_auth(token), params=params)
    assert response.status_code == 200, response.text
    payload: dict[str, Any] = response.json()
    return payload


def _page(client: TestClient, token: str, **params: str) -> dict[str, Any]:
    response = client.get("/api/v1/opportunities", headers=_auth(token), params=params)
    assert response.status_code == 200, response.text
    payload: dict[str, Any] = response.json()
    return payload


def _all_pages(client: TestClient, token: str, **params: str) -> list[str]:
    """Every id of a filtered list, one item per page, following the cursor."""
    ids: list[str] = []
    cursor: str | None = None
    while True:
        page = _page(client, token, limit="1", **params, **({"cursor": cursor} if cursor else {}))
        ids.extend(item["opportunity_id"] for item in page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            return ids


def test_counts_and_new_filters_never_include_another_users_relations(
    postgresql_engine: Engine,
) -> None:
    shared_discovered_at = datetime.now(UTC) - timedelta(days=1)
    shared_id, shared_posting = _import_shared_job(postgresql_engine, shared_discovered_at, "2201")
    other_shared_id, _ = _import_shared_job(postgresql_engine, shared_discovered_at, "2202")
    with _client(postgresql_engine) as client:
        _import_profile(client, _FIRST, _FIRST_TOKEN)
        _import_profile(client, _SECOND, _SECOND_TOKEN)
        first_private = _import_private_job(client, _FIRST, _FIRST_TOKEN, "tenant-a-001")
        second_private = _import_private_job(client, _SECOND, _SECOND_TOKEN, "tenant-b-001")

        # The second user's evaluations of both shared opportunities are
        # recommended; the first user's own evaluation of one is not.
        for opportunity_id in (shared_id, other_shared_id):
            _evaluate(client, _SECOND_TOKEN, opportunity_id)
            _set_recommendation(postgresql_engine, _SECOND, opportunity_id, "recommended")
        _evaluate(client, _FIRST_TOKEN, shared_id)
        _set_recommendation(postgresql_engine, _FIRST, shared_id, "low_priority")
        # Only the second user saves and applies.
        decision = client.put(
            f"/api/v1/opportunities/{shared_id}/decision",
            headers=_auth(_SECOND_TOKEN),
            json={"decision": "saved", "expected_revision": 0},
        )
        assert decision.status_code == 200, decision.text
        _apply(client, _SECOND_TOKEN, shared_id, shared_posting)
        _apply(
            client,
            _SECOND_TOKEN,
            second_private["opportunity_id"],
            second_private["source_posting_id"],
        )

        first = _overview(client, _FIRST_TOKEN)
        second = _overview(client, _SECOND_TOKEN)
        first_recommended = _page(client, _FIRST_TOKEN, recommendation="recommended")
        first_low = _ids(client, _FIRST_TOKEN, recommendation="low_priority")
        second_recommended_page = _page(
            client, _SECOND_TOKEN, recommendation="recommended", limit="1"
        )
        second_recommended = _all_pages(client, _SECOND_TOKEN, recommendation="recommended")
        first_applied = _page(client, _FIRST_TOKEN, applied="true")
        first_not_applied = _ids(client, _FIRST_TOKEN, applied="false")
        second_applied = _all_pages(client, _SECOND_TOKEN, applied="true")
        second_not_applied = _ids(client, _SECOND_TOKEN, applied="false")
        first_new = _overview(client, _FIRST_TOKEN, new_since=shared_discovered_at.isoformat())
        first_new_past = _overview(
            client,
            _FIRST_TOKEN,
            new_since=(shared_discovered_at - timedelta(seconds=1)).isoformat(),
        )

    # The first user sees both shared opportunities and its own, with none of
    # the second user's evaluations, decision or applications.
    assert first["opportunities"]["total"] == 3
    assert first["opportunities"]["recommended"] == 0
    assert first["opportunities"]["saved"] == 0
    assert first["opportunities"]["applied"] == 0
    assert first["opportunities"]["new_since"] is None
    assert first["evaluations"]["completed"] == 1
    assert first["evaluations"]["not_evaluated"] == 2
    assert first_recommended == {"items": [], "next_cursor": None}
    assert first_low == [shared_id]
    assert first_applied == {"items": [], "next_cursor": None}
    assert sorted(first_not_applied) == sorted(
        [shared_id, other_shared_id, first_private["opportunity_id"]]
    )

    assert second["opportunities"]["total"] == 3
    assert second["opportunities"]["recommended"] == 2
    assert second["opportunities"]["saved"] == 1
    assert second["opportunities"]["applied"] == 2
    assert second["evaluations"]["completed"] == 2
    assert len(second_recommended_page["items"]) == 1
    assert second_recommended_page["next_cursor"]
    assert sorted(second_recommended) == sorted([shared_id, other_shared_id])
    assert sorted(second_applied) == sorted([shared_id, second_private["opportunity_id"]])
    assert second_not_applied == [other_shared_id]
    # Counts and filtered lists agree.
    assert len(second_recommended) == second["opportunities"]["recommended"]
    assert len(second_applied) == second["opportunities"]["applied"]

    # "New" is strictly after the given time, on the primary posting discovery.
    assert first_new["opportunities"]["new_since"] == 1
    assert first_new_past["opportunities"]["new_since"] == 3


def test_evaluation_counts_cover_every_state(postgresql_engine: Engine) -> None:
    states = ["completed", "pending", "stale", "failed", "archived"]
    with _client(postgresql_engine) as client:
        _import_profile(client, _FIRST, _FIRST_TOKEN)
        evaluated = []
        for index, _state in enumerate(states):
            job = _import_private_job(client, _FIRST, _FIRST_TOKEN, f"state-{index}")
            _evaluate(client, _FIRST_TOKEN, job["opportunity_id"])
            evaluated.append(job["opportunity_id"])
        _import_private_job(client, _FIRST, _FIRST_TOKEN, "state-none")
        with postgresql_engine.begin() as connection:
            for opportunity_id, state in zip(evaluated, states, strict=True):
                connection.execute(
                    text(
                        "UPDATE matching_user_job_matches SET analysis_status = :state "
                        "WHERE user_id = :user_id AND opportunity_id = :opportunity_id"
                    ),
                    {"state": state, "user_id": _FIRST, "opportunity_id": opportunity_id},
                )
        overview = _overview(client, _FIRST_TOKEN)
        stale = _ids(client, _FIRST_TOKEN, analysis_status="stale")

    assert overview["evaluations"] == {
        "completed": 1,
        "pending": 1,
        "stale": 1,
        "failed": 1,
        "archived": 1,
        "not_evaluated": 1,
    }
    assert stale == [evaluated[2]]


def test_source_states_expose_public_categories_only(postgresql_engine: Engine) -> None:
    now = datetime.now(UTC)
    with postgresql_engine.begin() as connection:
        for source_id, failures, code in [
            ("fonte-ficticia-b", 2, "network_error"),
            ("fonte-ficticia-a", 0, None),
            ("fonte-ficticia-c", 1, "codigo_interno_novo_ficticio"),
        ]:
            connection.execute(
                text(
                    "INSERT INTO source_sync_states (source_id, last_attempt_at, "
                    "last_remote_success_at, next_allowed_at, cursor, etag, last_modified, "
                    "consecutive_failures, last_error_code) VALUES (:source_id, :now, :now, "
                    ":next, 'cursor-ficticio', 'etag-ficticio', 'modified-ficticio', "
                    ":failures, :code)"
                ),
                {
                    "source_id": source_id,
                    "now": now,
                    "next": now + timedelta(hours=1),
                    "failures": failures,
                    "code": code,
                },
            )
    with _client(postgresql_engine) as client:
        response = client.get("/api/v1/sources", headers=_auth(_FIRST_TOKEN))

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [item["source_id"] for item in items] == [
        "fonte-ficticia-a",
        "fonte-ficticia-b",
        "fonte-ficticia-c",
    ]
    assert set(items[0]) == {
        "source_id",
        "last_attempt_at",
        "last_remote_success_at",
        "last_data_change_at",
        "next_allowed_at",
        "consecutive_failures",
        "last_error_category",
    }
    assert [item["last_error_category"] for item in items] == [None, "network", "unknown"]
    for internal in ("codigo_interno_novo_ficticio", "cursor-ficticio", "etag-ficticio"):
        assert internal not in response.text


def test_location_groups_come_from_the_loaded_policy(postgresql_engine: Engine) -> None:
    rules = load_business_rules(_RULES)
    with _client(postgresql_engine) as client:
        response = client.get("/api/v1/location-groups", headers=_auth(_FIRST_TOKEN))

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["policy_id"] == rules.policy_id
    assert payload["revision"] == rules.revision
    assert payload["items"] == [
        {
            "id": group.id,
            "label": group.label,
            "country_code": group.country_code,
            "state_code": group.state_code,
        }
        for group in rules.location_groups
    ]


def test_new_reads_require_a_principal_and_an_aware_time(postgresql_engine: Engine) -> None:
    with _client(postgresql_engine) as client:
        anonymous = [
            client.get(path).status_code
            for path in ("/api/v1/overview", "/api/v1/sources", "/api/v1/location-groups")
        ]
        naive = client.get(
            "/api/v1/overview",
            headers=_auth(_FIRST_TOKEN),
            params={"new_since": "2026-12-01T10:00:00"},
        )

    assert anonymous == [401, 401, 401]
    assert naive.status_code == 422
