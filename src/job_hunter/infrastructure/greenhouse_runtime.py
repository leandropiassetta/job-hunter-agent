"""Build the operational runtime for one reviewed Greenhouse board."""

import hashlib
import json

import httpx

from job_hunter.application.operations import public_source_cache_key
from job_hunter.application.public_sources import PublicSourceConnectorError
from job_hunter.application.source_worker import PublicSourceRuntime
from job_hunter.collectors.greenhouse import (
    GREENHOUSE_ADAPTER_VERSION,
    GREENHOUSE_SCHEMA_VERSION,
    GreenhouseJobBoardConnector,
)
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig


def greenhouse_source_config_sha256(config: GreenhouseSourceConfig) -> str:
    payload = json.dumps(
        config.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def build_greenhouse_runtime(
    config: GreenhouseSourceConfig,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> PublicSourceRuntime:
    if not config.enabled or not config.access_approved:
        raise PublicSourceConnectorError(
            "Greenhouse source is not enabled and approved",
            code="source_not_approved",
        )
    config_sha256 = greenhouse_source_config_sha256(config)
    monitoring = config.monitoring
    return PublicSourceRuntime(
        source_id=config.source_id,
        source_config_sha256=config_sha256,
        cache_key=public_source_cache_key(
            config.source_id,
            config_sha256,
            GREENHOUSE_ADAPTER_VERSION,
            GREENHOUSE_SCHEMA_VERSION,
        ),
        cache_ttl_seconds=monitoring.cache_ttl_seconds,
        poll_interval_seconds=monitoring.poll_interval_seconds,
        max_attempts=monitoring.max_attempts,
        base_backoff_seconds=monitoring.base_backoff_seconds,
        max_backoff_seconds=monitoring.max_backoff_seconds,
        jitter_seconds=monitoring.jitter_seconds,
        lease_seconds=monitoring.lease_seconds,
        connector=GreenhouseJobBoardConnector(config, transport=transport),
    )
