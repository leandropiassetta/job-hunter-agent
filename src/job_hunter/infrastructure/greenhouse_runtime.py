"""Build the operational runtime for one reviewed Greenhouse board."""

import httpx

from job_hunter.application.source_worker import PublicSourceRuntime
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.infrastructure.public_source_runtime import (
    build_public_source_runtime,
    public_source_config_sha256,
)


def greenhouse_source_config_sha256(config: GreenhouseSourceConfig) -> str:
    return public_source_config_sha256(config)


def build_greenhouse_runtime(
    config: GreenhouseSourceConfig,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> PublicSourceRuntime:
    return build_public_source_runtime(config, transport=transport)
