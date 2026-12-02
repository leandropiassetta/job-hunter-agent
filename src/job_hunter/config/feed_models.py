"""Validated settings for the continuous feed worker (ADR-0027)."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator, model_validator

from job_hunter.config.models import ConfigModel


class FeedWorkerConfig(ConfigModel):
    """Version 1 lists Greenhouse files; version 2 one curated list (ADR-0028)."""

    schema_version: int = Field(default=1, ge=1, le=2)
    cycle_interval_seconds: int = Field(default=300, ge=10, le=86_400)
    user_page_size: int = Field(default=100, ge=1, le=1000)
    max_initial_matches_per_user: int = Field(default=25, ge=0, le=1000)
    max_matching_jobs_per_user: int = Field(default=25, ge=0, le=1000)
    greenhouse_sources: list[Path] = Field(default_factory=list, max_length=100)
    curated_sources: Path | None = None

    @field_validator("greenhouse_sources")
    @classmethod
    def sources_are_unique(cls, values: list[Path]) -> list[Path]:
        if len(values) != len(set(values)):
            raise ValueError("feed sources must be listed once")
        return values

    @model_validator(mode="after")
    def fields_match_the_schema_version(self) -> FeedWorkerConfig:
        if self.schema_version == 1 and self.curated_sources is not None:
            raise ValueError("feed schema version 1 lists greenhouse_sources only")
        if self.schema_version == 2:
            if self.greenhouse_sources:
                raise ValueError(
                    "feed schema version 2 uses curated_sources, not greenhouse_sources"
                )
            if self.curated_sources is None:
                raise ValueError("feed schema version 2 requires curated_sources")
        return self
