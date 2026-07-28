"""Bounded local-file adapter for reviewed Greenhouse source configuration."""

import tomllib
from pathlib import Path

from pydantic import ValidationError

from job_hunter.application.public_sources import PublicSourceConnectorError
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.config.loader import parse_toml_model

MAX_LOCAL_SOURCE_CONFIG_BYTES = 64 * 1024


class LocalSourceConfigError(PublicSourceConnectorError):
    """Raised when a local source configuration cannot be trusted."""


def load_local_greenhouse_source(
    path: Path,
    *,
    allowed_root: Path,
) -> GreenhouseSourceConfig:
    if path.suffix.casefold() != ".toml":
        raise LocalSourceConfigError("Greenhouse source configuration must be a TOML file")

    root = allowed_root.resolve()
    candidate = path.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise LocalSourceConfigError(
            "Greenhouse source configuration must remain inside the allowed root"
        ) from error

    try:
        with candidate.open("rb") as source:
            raw_document = source.read(MAX_LOCAL_SOURCE_CONFIG_BYTES + 1)
    except FileNotFoundError as error:
        raise LocalSourceConfigError("Greenhouse source configuration was not found") from error
    except OSError as error:
        raise LocalSourceConfigError("Greenhouse source configuration could not be read") from error

    if len(raw_document) > MAX_LOCAL_SOURCE_CONFIG_BYTES:
        raise LocalSourceConfigError("Greenhouse source configuration exceeds the size limit")
    if not raw_document or not raw_document.strip():
        raise LocalSourceConfigError("Greenhouse source configuration is empty")

    try:
        return parse_toml_model(raw_document, GreenhouseSourceConfig)
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise LocalSourceConfigError("Greenhouse source configuration is invalid") from error
