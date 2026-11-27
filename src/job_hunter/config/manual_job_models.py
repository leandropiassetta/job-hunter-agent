"""Typed schema for a private local manual job document."""

from uuid import UUID

from pydantic import AnyHttpUrl, AwareDatetime, Field

from job_hunter.config.models import ConfigModel
from job_hunter.domain.catalog import SourcePostingContent


class LocalManualJobDocument(ConfigModel):
    schema_version: int = Field(default=1, ge=1)
    user_id: UUID
    idempotency_key: str = Field(min_length=1, max_length=200)
    original_url: AnyHttpUrl | None = None
    source_published_at: AwareDatetime | None = None
    job: SourcePostingContent
