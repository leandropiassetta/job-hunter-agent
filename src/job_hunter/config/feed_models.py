"""Validated settings for the continuous feed worker (ADR-0027)."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator

from job_hunter.config.models import ConfigModel


class FeedWorkerConfig(ConfigModel):
    schema_version: int = Field(default=1, ge=1)
    cycle_interval_seconds: int = Field(default=300, ge=10, le=86_400)
    user_page_size: int = Field(default=100, ge=1, le=1000)
    max_initial_matches_per_user: int = Field(default=25, ge=0, le=1000)
    max_matching_jobs_per_user: int = Field(default=25, ge=0, le=1000)
    greenhouse_sources: list[Path] = Field(default_factory=list, max_length=100)

    @field_validator("greenhouse_sources")
    @classmethod
    def sources_are_unique(cls, values: list[Path]) -> list[Path]:
        if len(values) != len(set(values)):
            raise ValueError("feed sources must be listed once")
        return values
