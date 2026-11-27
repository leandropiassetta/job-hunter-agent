"""Typed configuration for one reviewed Greenhouse public job board."""

from datetime import date

from pydantic import AnyHttpUrl, Field, model_validator

from job_hunter.config.models import ConfigModel


class GreenhouseMonitoringConfig(ConfigModel):
    poll_interval_seconds: int = Field(default=3600, ge=60, le=604_800)
    cache_ttl_seconds: int = Field(default=900, ge=0, le=86_400)
    max_attempts: int = Field(default=3, ge=1, le=10)
    base_backoff_seconds: int = Field(default=30, ge=1, le=3600)
    max_backoff_seconds: int = Field(default=1800, ge=1, le=86_400)
    jitter_seconds: int = Field(default=10, ge=0, le=300)
    lease_seconds: int = Field(default=180, ge=30, le=3600)

    @model_validator(mode="after")
    def valid_retry_and_lease_limits(self) -> "GreenhouseMonitoringConfig":
        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("maximum backoff cannot be lower than base backoff")
        return self


class GreenhouseSourceConfig(ConfigModel):
    """A source instance; network destination remains fixed in the adapter."""

    schema_version: int = Field(default=1, ge=1, le=1)
    source_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,99}$")
    enabled: bool = False
    board_token: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    company_name: str = Field(min_length=1, max_length=200)
    access_approved: bool = False
    policy_documentation_url: AnyHttpUrl
    policy_reviewed_at: date
    timeout_seconds: float = Field(default=20.0, ge=1.0, le=60.0)
    max_response_bytes: int = Field(
        default=5 * 1024 * 1024,
        ge=1024,
        le=20 * 1024 * 1024,
    )
    max_jobs: int = Field(default=5000, ge=1, le=20_000)
    monitoring: GreenhouseMonitoringConfig = Field(default_factory=GreenhouseMonitoringConfig)

    @model_validator(mode="after")
    def enabled_source_requires_review(self) -> "GreenhouseSourceConfig":
        if self.enabled and not self.access_approved:
            raise ValueError("enabled Greenhouse source requires explicit access approval")
        if self.policy_documentation_url.host not in {
            "developers.greenhouse.io",
            "support.greenhouse.io",
        }:
            raise ValueError("policy documentation must use an official Greenhouse host")
        if (
            self.policy_documentation_url.username is not None
            or self.policy_documentation_url.password is not None
        ):
            raise ValueError("policy documentation URL cannot contain credentials")
        if self.monitoring.lease_seconds <= self.timeout_seconds:
            raise ValueError("worker lease must be longer than the connector timeout")
        return self
