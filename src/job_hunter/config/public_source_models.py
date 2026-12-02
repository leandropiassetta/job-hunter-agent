"""Lever, Ashby and the curated source list (ADR-0028)."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, ClassVar, Literal, Self

from pydantic import Field, TypeAdapter, model_validator

from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.config.models import ConfigModel
from job_hunter.config.source_config_base import PublicSourceConfigBase

_BOARD_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"


class LeverSourceConfig(PublicSourceConfigBase):
    connector_label: ClassVar[str] = "Lever"
    policy_hosts: ClassVar[frozenset[str]] = frozenset({"github.com", "help.lever.co"})

    connector: Literal["lever"]
    site: str = Field(pattern=_BOARD_PATTERN)
    region: Literal["global", "eu"] = "global"
    page_size: int = Field(default=100, ge=1, le=1000)

    @property
    def collection_deadline_seconds(self) -> float:
        """Half of the lease: pagination ends before it, leaving time to import."""

        return self.monitoring.lease_seconds / 2

    @model_validator(mode="after")
    def pagination_fits_in_the_lease(self) -> Self:
        if self.collection_deadline_seconds <= self.timeout_seconds:
            raise ValueError("Lever lease must exceed twice the request timeout for pagination")
        return self

    def official_policy_url(self) -> bool:
        url = self.policy_documentation_url
        if url.host == "github.com":
            return (url.path or "").startswith("/lever/postings-api")
        return super().official_policy_url()


class AshbySourceConfig(PublicSourceConfigBase):
    connector_label: ClassVar[str] = "Ashby"
    policy_hosts: ClassVar[frozenset[str]] = frozenset({"developers.ashbyhq.com"})

    connector: Literal["ashby"]
    job_board_name: str = Field(pattern=_BOARD_PATTERN)


PublicSourceConfig = GreenhouseSourceConfig | LeverSourceConfig | AshbySourceConfig

# Validates one curated entry in isolation (ADR-0028, decision 4).
CURATED_SOURCE_ENTRY: TypeAdapter[PublicSourceConfig] = TypeAdapter(
    Annotated[
        GreenhouseSourceConfig | LeverSourceConfig | AshbySourceConfig,
        Field(discriminator="connector"),
    ]
)


class CuratedSourceEnvelope(ConfigModel):
    """The reviewed list; entries stay raw so one bad entry never blocks the rest."""

    schema_version: int = Field(default=1, ge=1, le=1)
    revision: int = Field(ge=1)
    reviewed_at: date
    sources: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
