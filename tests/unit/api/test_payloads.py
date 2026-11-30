"""Canonical identity of pasted jobs and dashboard profile commands."""

from datetime import UTC, datetime
from uuid import UUID

from job_hunter.api.payloads import (
    build_dashboard_job_command,
    build_dashboard_profile_command,
    pasted_job_idempotency_key,
)
from job_hunter.api.schemas import DashboardJobRequest, DashboardProfileRequest
from job_hunter.domain.enums import ProfileSourceKind

_USER = UUID("00000000-0000-4000-8000-000000000001")
_OTHER_USER = UUID("00000000-0000-4000-8000-000000000002")
_NOW = datetime(2026, 11, 30, 12, tzinfo=UTC)


def _job(**overrides: object) -> DashboardJobRequest:
    payload: dict[str, object] = {
        "original_url": "https://jobs.example.test/fictional-1",
        "job": {
            "title": "Pessoa Desenvolvedora Ficticia",
            "company": "Empresa Ficticia",
            "description": "Vaga inteiramente ficticia.",
            "requirements": ["Python", "PostgreSQL"],
        },
    }
    payload.update(overrides)
    return DashboardJobRequest.model_validate(payload)


def test_equivalent_pasted_jobs_share_one_identity() -> None:
    explicit_defaults = _job(
        job={
            "requirements": ["Python", "PostgreSQL", "Python"],
            "description": "Vaga inteiramente ficticia.",
            "company": "Empresa Ficticia",
            "title": "Pessoa Desenvolvedora Ficticia",
            "availability": "unknown",
            "work_mode": "unknown",
        }
    )

    assert pasted_job_idempotency_key(_USER, _job()) == pasted_job_idempotency_key(
        _USER, explicit_defaults
    )


def test_changed_content_url_or_user_creates_a_new_identity() -> None:
    original = pasted_job_idempotency_key(_USER, _job())
    changed_content = pasted_job_idempotency_key(
        _USER,
        _job(
            job={
                "title": "Pessoa Desenvolvedora Ficticia",
                "company": "Empresa Ficticia",
                "description": "Vaga inteiramente ficticia, revisada.",
                "requirements": ["Python", "PostgreSQL"],
            }
        ),
    )
    changed_url = pasted_job_idempotency_key(
        _USER, _job(original_url="https://jobs.example.test/fictional-2")
    )
    other_user = pasted_job_idempotency_key(_OTHER_USER, _job())

    assert len({original, changed_content, changed_url, other_user}) == 4
    assert original.startswith("pasted-")
    assert len(original) <= 200


def test_job_command_is_private_to_the_principal_and_bound_to_the_key() -> None:
    request = _job()
    command = build_dashboard_job_command(_USER, request, recorded_at=_NOW)

    assert command.user_id == _USER
    assert command.idempotency_key == pasted_job_idempotency_key(_USER, request)
    assert command.content == request.job
    assert command.source_reference == "dashboard-paste"
    assert str(command.original_url) == "https://jobs.example.test/fictional-1"


def test_profile_command_keeps_the_existing_display_name() -> None:
    request = DashboardProfileRequest.model_validate(
        {
            "display_name": "Nome Enviado Pelo Cliente",
            "resume": {"candidate_name": "Pessoa Ficticia", "location": {"country_code": "BR"}},
            "preferences": {},
        }
    )

    existing = build_dashboard_profile_command(
        _USER,
        request,
        existing_display_name="Pessoa OIDC Ficticia",
        recorded_at=_NOW,
        actor="test-actor",
    )
    first = build_dashboard_profile_command(
        _USER,
        request,
        existing_display_name=None,
        recorded_at=_NOW,
        actor="test-actor",
    )
    without_name = build_dashboard_profile_command(
        _USER,
        request.model_copy(update={"display_name": None}),
        existing_display_name=None,
        recorded_at=_NOW,
        actor="test-actor",
    )

    assert existing.user_display_name == "Pessoa OIDC Ficticia"
    assert first.user_display_name == "Nome Enviado Pelo Cliente"
    assert without_name.user_display_name == "Pessoa Ficticia"
    assert existing.resume_source.kind is ProfileSourceKind.MANUAL_ENTRY
    assert existing.resume_source.content_sha256 != existing.preference_source.content_sha256
    assert existing.user_id == _USER
