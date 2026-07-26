"""Local profile import integration tests with fictitious data."""

import subprocess
from datetime import datetime
from pathlib import Path

from job_hunter.application.profile import ProfileService
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import (
    InMemoryProfileUnitOfWorkFactory,
)


def test_example_local_profile_import_is_complete_and_traceable(
    reference_time: datetime,
) -> None:
    path = Path("config/profile_import.example.toml")
    command = build_local_profile_import(
        path,
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    repository = InMemoryProfileRepository()
    service = ProfileService(InMemoryProfileUnitOfWorkFactory(repository))

    result = service.import_profile(command)

    assert result.user.display_name == "Pessoa Ficticia"
    assert result.resume_version.source.reference == path.name
    assert "/" not in result.resume_version.source.reference
    assert result.resume_version.source.artifact_sha256 is not None
    assert (
        result.resume_version.source.artifact_sha256
        == result.preference_version.source.artifact_sha256
    )
    assert result.resume_version.source.content_sha256 != (
        result.preference_version.source.content_sha256
    )
    assert result.resume_version.content.experiences[0].employer == "Empresa Ficticia"
    assert service.get_active_profile(result.user.user_id).user == result.user


def test_private_local_profile_files_are_not_tracked_by_git() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "--", "config/local"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()

    assert tracked in ([], ["config/local/.gitkeep"])
