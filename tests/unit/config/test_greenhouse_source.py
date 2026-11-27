"""Validation tests for reviewed Greenhouse source configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.config.loader import load_greenhouse_source
from job_hunter.infrastructure.local_greenhouse_source import (
    LocalSourceConfigError,
    load_local_greenhouse_source,
)


def _config_text(*, enabled: bool = True, approved: bool = True) -> str:
    return f"""
schema_version = 1
source_id = "greenhouse-empresa-ficticia"
enabled = {str(enabled).lower()}
board_token = "empresa-ficticia"
company_name = "Empresa Ficticia"
access_approved = {str(approved).lower()}
policy_documentation_url = "https://developers.greenhouse.io/job-board.html"
policy_reviewed_at = 2026-07-28
timeout_seconds = 10.0
max_response_bytes = 4096
max_jobs = 20
""".strip()


def test_repository_example_is_fictitious_and_disabled() -> None:
    config = load_greenhouse_source(Path("config/greenhouse_source.example.toml"))

    assert not config.enabled
    assert not config.access_approved
    assert config.source_id == "greenhouse-empresa-ficticia"


def test_enabled_source_requires_explicit_approval_and_official_policy_url() -> None:
    with pytest.raises(ValidationError, match="explicit access approval"):
        GreenhouseSourceConfig.model_validate(
            {
                "source_id": "greenhouse-empresa-ficticia",
                "enabled": True,
                "board_token": "empresa-ficticia",
                "company_name": "Empresa Ficticia",
                "access_approved": False,
                "policy_documentation_url": ("https://developers.greenhouse.io/job-board.html"),
                "policy_reviewed_at": "2026-07-28",
            }
        )

    with pytest.raises(ValidationError, match="official Greenhouse host"):
        GreenhouseSourceConfig.model_validate(
            {
                "source_id": "greenhouse-empresa-ficticia",
                "board_token": "empresa-ficticia",
                "company_name": "Empresa Ficticia",
                "policy_documentation_url": "https://jobs.example.test/policy",
                "policy_reviewed_at": "2026-07-28",
            }
        )


def test_local_source_loader_enforces_root_and_size(
    tmp_path: Path,
) -> None:
    allowed_root = tmp_path / "local"
    allowed_root.mkdir()
    valid_path = allowed_root / "greenhouse.toml"
    valid_path.write_text(_config_text(), encoding="utf-8")

    loaded = load_local_greenhouse_source(valid_path, allowed_root=allowed_root)

    assert loaded.enabled
    outside = tmp_path / "outside.toml"
    outside.write_text(_config_text(), encoding="utf-8")
    with pytest.raises(LocalSourceConfigError, match="allowed root"):
        load_local_greenhouse_source(outside, allowed_root=allowed_root)
