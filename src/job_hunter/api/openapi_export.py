"""Deterministic export of the OpenAPI document, the source of the SPA contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, NoReturn
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import Engine, create_engine

from job_hunter.api.app import create_app
from job_hunter.api.settings import ApiSettings

# Fictitious export-only configuration: the document does not depend on it.
_EXPORT_USER_ID = UUID("00000000-0000-4000-8000-000000000000")
_EXPORT_TOKEN = "openapi-export-only-not-a-credential"
_RULES_PATH = Path(__file__).resolve().parents[3] / "config" / "business_rules.example.toml"


class DatabaseAccessForbiddenError(RuntimeError):
    """Raised when the OpenAPI export tries to reach a database."""


def _refuse_connection() -> NoReturn:
    raise DatabaseAccessForbiddenError("the OpenAPI export must not connect to a database")


def forbidden_engine() -> Engine:
    """Engine whose connector refuses every connection attempt."""
    return create_engine("postgresql+psycopg://", creator=_refuse_connection)


def export_settings() -> ApiSettings:
    return ApiSettings(
        database_url=SecretStr("postgresql+psycopg://openapi-export.invalid/none"),
        local_user_id=_EXPORT_USER_ID,
        local_api_token=SecretStr(_EXPORT_TOKEN),
        rules_path=_RULES_PATH,
    )


def build_openapi_document() -> dict[str, Any]:
    return create_app(export_settings(), engine=forbidden_engine()).openapi()


def render_openapi() -> str:
    return json.dumps(build_openapi_document(), ensure_ascii=True, indent=2, sort_keys=True) + "\n"
