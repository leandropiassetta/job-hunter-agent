"""Validated operational settings for deterministic matching workers."""

from __future__ import annotations

from pydantic import Field, model_validator

from job_hunter.config.models import ConfigModel


class MatchingOperationsConfig(ConfigModel):
    schema_version: int = Field(default=1, ge=1)
    scan_batch_size: int = Field(default=100, ge=1, le=1000)
    max_attempts: int = Field(default=3, ge=1, le=10)
    base_backoff_seconds: int = Field(default=30, ge=1, le=3600)
    max_backoff_seconds: int = Field(default=1800, ge=1, le=86_400)
    jitter_seconds: int = Field(default=10, ge=0, le=300)
    lease_seconds: int = Field(default=300, ge=30, le=3600)

    @model_validator(mode="after")
    def valid_backoff(self) -> MatchingOperationsConfig:
        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("maximum backoff cannot be lower than base backoff")
        return self
