"""Typed configuration for one reviewed Greenhouse public job board."""

from typing import ClassVar, Literal

from pydantic import Field

from job_hunter.config.source_config_base import (
    PublicSourceConfigBase,
    PublicSourceMonitoringConfig,
)

# Kept as the Greenhouse name of the shared monitoring settings.
GreenhouseMonitoringConfig = PublicSourceMonitoringConfig


class GreenhouseSourceConfig(PublicSourceConfigBase):
    """A source instance; network destination remains fixed in the adapter."""

    connector_label: ClassVar[str] = "Greenhouse"
    policy_hosts: ClassVar[frozenset[str]] = frozenset(
        {"developers.greenhouse.io", "support.greenhouse.io"}
    )

    connector: Literal["greenhouse"] = "greenhouse"
    board_token: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
