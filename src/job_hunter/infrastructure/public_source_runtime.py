"""Build the operational runtime of one reviewed public source (ADR-0028)."""

from __future__ import annotations

import hashlib
import json

import httpx

from job_hunter.application.operations import public_source_cache_key
from job_hunter.application.public_sources import PublicSourceConnector, PublicSourceConnectorError
from job_hunter.application.source_worker import PublicSourceRuntime
from job_hunter.collectors.ashby import (
    ASHBY_ADAPTER_VERSION,
    ASHBY_SCHEMA_VERSION,
    AshbyJobBoardConnector,
)
from job_hunter.collectors.greenhouse import (
    GREENHOUSE_ADAPTER_VERSION,
    GREENHOUSE_SCHEMA_VERSION,
    GreenhouseJobBoardConnector,
)
from job_hunter.collectors.lever import (
    LEVER_ADAPTER_VERSION,
    LEVER_SCHEMA_VERSION,
    LeverPostingsConnector,
)
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.config.public_source_models import (
    AshbySourceConfig,
    LeverSourceConfig,
    PublicSourceConfig,
)


def public_source_config_sha256(config: PublicSourceConfig) -> str:
    """Hash of the reviewed configuration that scheduled jobs must match.

    The Greenhouse discriminator is left out so existing Greenhouse jobs and
    cache keys keep their identity after the field was introduced.
    """

    payload = config.model_dump(mode="json")
    if payload.get("connector") == "greenhouse":
        del payload["connector"]
    encoded = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(encoded.encode()).hexdigest()


def build_public_source_runtime(
    config: PublicSourceConfig,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> PublicSourceRuntime:
    if not config.enabled or not config.access_approved:
        raise PublicSourceConnectorError(
            f"{config.connector_label} source is not enabled and approved",
            code="source_not_approved",
        )
    connector: PublicSourceConnector
    if isinstance(config, GreenhouseSourceConfig):
        connector = GreenhouseJobBoardConnector(config, transport=transport)
        versions = (GREENHOUSE_ADAPTER_VERSION, GREENHOUSE_SCHEMA_VERSION)
    elif isinstance(config, LeverSourceConfig):
        connector = LeverPostingsConnector(config, transport=transport)
        versions = (LEVER_ADAPTER_VERSION, LEVER_SCHEMA_VERSION)
    elif isinstance(config, AshbySourceConfig):
        connector = AshbyJobBoardConnector(config, transport=transport)
        versions = (ASHBY_ADAPTER_VERSION, ASHBY_SCHEMA_VERSION)
    else:  # pragma: no cover - the union is closed
        raise PublicSourceConnectorError("unsupported connector", code="invalid_source_config")
    config_sha256 = public_source_config_sha256(config)
    monitoring = config.monitoring
    return PublicSourceRuntime(
        source_id=config.source_id,
        source_config_sha256=config_sha256,
        cache_key=public_source_cache_key(config.source_id, config_sha256, *versions),
        cache_ttl_seconds=monitoring.cache_ttl_seconds,
        poll_interval_seconds=monitoring.poll_interval_seconds,
        max_attempts=monitoring.max_attempts,
        base_backoff_seconds=monitoring.base_backoff_seconds,
        max_backoff_seconds=monitoring.max_backoff_seconds,
        jitter_seconds=monitoring.jitter_seconds,
        lease_seconds=monitoring.lease_seconds,
        connector=connector,
    )
