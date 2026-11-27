"""Factories that bridge validated source configuration to domain objects."""

from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.discovery import KnownSource


def known_sources_from_config(config: SourceRegistryConfig) -> list[KnownSource]:
    return [
        KnownSource(
            source_id=source.id,
            display_name=source.display_name,
            domains=source.domains,
            connector_id=source.connector_id,
            access_method=source.access_method,
            permission_status=source.permission_status,
            enabled=source.enabled,
        )
        for source in config.sources
        if source.domains
    ]
