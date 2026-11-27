"""Typed schema for a private local profile import document."""

from uuid import UUID

from pydantic import Field

from job_hunter.config.models import ConfigModel
from job_hunter.domain.models import NonEmptyString
from job_hunter.domain.profile import PreferenceContent, ResumeContent


class LocalProfileDocument(ConfigModel):
    schema_version: int = Field(default=1, ge=1)
    user_id: UUID
    user_display_name: NonEmptyString
    resume: ResumeContent
    preferences: PreferenceContent
