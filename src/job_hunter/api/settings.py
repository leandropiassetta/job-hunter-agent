"""Validated local API settings sourced exclusively from environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class ApiSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    database_url: str = Field(min_length=1)
    local_user_id: UUID
    local_api_token: SecretStr = Field(min_length=24)
    rules_path: Path = Path("config/business_rules.example.toml")

    @classmethod
    def from_environment(cls) -> ApiSettings:
        database_url = os.environ.get("JOB_HUNTER_DATABASE_URL")
        local_user_id = os.environ.get("JOB_HUNTER_LOCAL_USER_ID")
        local_api_token = os.environ.get("JOB_HUNTER_LOCAL_API_TOKEN")
        missing = [
            name
            for name, value in (
                ("JOB_HUNTER_DATABASE_URL", database_url),
                ("JOB_HUNTER_LOCAL_USER_ID", local_user_id),
                ("JOB_HUNTER_LOCAL_API_TOKEN", local_api_token),
            )
            if not value
        ]
        if missing:
            raise ValueError("missing required local API settings: " + ", ".join(missing))
        assert database_url is not None
        assert local_user_id is not None
        assert local_api_token is not None
        return cls(
            database_url=database_url,
            local_user_id=UUID(local_user_id),
            local_api_token=SecretStr(local_api_token),
            rules_path=Path(
                os.environ.get(
                    "JOB_HUNTER_RULES_PATH",
                    "config/business_rules.example.toml",
                )
            ),
        )
