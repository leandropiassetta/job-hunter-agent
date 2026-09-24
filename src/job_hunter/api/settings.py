"""Validated API and authentication settings sourced from the environment."""

from __future__ import annotations

import os
from enum import StrEnum
from pathlib import Path
from typing import Self
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

from job_hunter.config.environment import environment_value
from job_hunter.domain.identity import normalize_oidc_issuer


class AuthenticationMode(StrEnum):
    LOCAL = "local"
    OIDC = "oidc"


def _absolute_https_url(value: str, *, label: str, root_only: bool = False) -> str:
    if value != value.strip():
        raise ValueError(f"{label} must not contain surrounding whitespace")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.hostname is None:
        raise ValueError(f"{label} must be an absolute HTTPS URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"{label} must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError(f"{label} must not contain query parameters or fragments")
    if root_only and parsed.path not in {"", "/"}:
        raise ValueError(f"{label} must not contain a path")
    return value.rstrip("/") if root_only else value


class ApiSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    database_url: SecretStr = Field(min_length=1)
    authentication_mode: AuthenticationMode = AuthenticationMode.LOCAL
    local_user_id: UUID | None = None
    local_api_token: SecretStr | None = Field(default=None, min_length=24)
    rules_path: Path = Path("config/business_rules.example.toml")

    public_base_url: str | None = None
    oidc_issuer: str | None = None
    oidc_metadata_url: str | None = None
    oidc_allowed_hosts: tuple[str, ...] = ()
    oidc_client_id: str | None = Field(default=None, min_length=1, max_length=256)
    oidc_client_secret: SecretStr | None = Field(default=None, min_length=8)
    oidc_transaction_key: SecretStr | None = None
    oidc_allow_registration: bool = False
    oidc_attempt_ttl_seconds: int = Field(default=300, ge=60, le=900)
    oidc_session_ttl_seconds: int = Field(default=28_800, ge=300, le=86_400)
    oidc_http_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    oidc_max_document_bytes: int = Field(default=262_144, ge=4096, le=1_048_576)

    @field_validator("public_base_url")
    @classmethod
    def valid_public_base_url(cls, value: str | None) -> str | None:
        return (
            _absolute_https_url(value, label="public base URL", root_only=True)
            if value is not None
            else None
        )

    @field_validator("oidc_issuer")
    @classmethod
    def valid_oidc_issuer(cls, value: str | None) -> str | None:
        return normalize_oidc_issuer(value) if value is not None else None

    @field_validator("oidc_metadata_url")
    @classmethod
    def valid_metadata_url(cls, value: str | None) -> str | None:
        return _absolute_https_url(value, label="OIDC metadata URL") if value is not None else None

    @field_validator("oidc_allowed_hosts")
    @classmethod
    def valid_allowed_hosts(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized: list[str] = []
        for value in values:
            candidate = value.strip().lower().rstrip(".")
            if not candidate or ":" in candidate or "/" in candidate:
                raise ValueError("OIDC allowed hosts must contain hostnames only")
            if candidate not in normalized:
                normalized.append(candidate)
        return tuple(normalized)

    @model_validator(mode="after")
    def complete_authentication_configuration(self) -> Self:
        if self.authentication_mode is AuthenticationMode.LOCAL:
            if self.local_user_id is None or self.local_api_token is None:
                raise ValueError("local authentication requires user id and API token")
            return self
        required = {
            "public_base_url": self.public_base_url,
            "oidc_issuer": self.oidc_issuer,
            "oidc_metadata_url": self.oidc_metadata_url,
            "oidc_client_id": self.oidc_client_id,
            "oidc_client_secret": self.oidc_client_secret,
            "oidc_transaction_key": self.oidc_transaction_key,
        }
        missing = [name for name, value in required.items() if value is None]
        if missing:
            raise ValueError("OIDC authentication requires: " + ", ".join(missing))
        if not self.oidc_allowed_hosts:
            raise ValueError("OIDC authentication requires at least one allowed endpoint host")
        assert self.oidc_metadata_url is not None
        metadata_host = urlsplit(self.oidc_metadata_url).hostname
        if (
            metadata_host is None
            or metadata_host.lower().rstrip(".") not in self.oidc_allowed_hosts
        ):
            raise ValueError("OIDC metadata host must be explicitly allowed")
        return self

    @property
    def callback_url(self) -> str:
        if self.public_base_url is None:
            raise ValueError("public base URL is unavailable in local mode")
        return f"{self.public_base_url}/auth/callback"

    @property
    def public_origin(self) -> str | None:
        return self.public_base_url

    @property
    def trusted_hosts(self) -> tuple[str, ...]:
        if self.public_base_url is None:
            return ("127.0.0.1", "localhost", "testserver")
        hostname = urlsplit(self.public_base_url).hostname
        assert hostname is not None
        return (hostname,)

    @classmethod
    def from_environment(cls) -> ApiSettings:
        database_url = environment_value("JOB_HUNTER_DATABASE_URL", required=True)
        assert database_url is not None
        mode = AuthenticationMode(os.environ.get("JOB_HUNTER_AUTH_MODE", "local"))
        rules_path = Path(
            os.environ.get(
                "JOB_HUNTER_RULES_PATH",
                "config/business_rules.example.toml",
            )
        )
        if mode is AuthenticationMode.LOCAL:
            user_id = os.environ.get("JOB_HUNTER_LOCAL_USER_ID")
            token = environment_value("JOB_HUNTER_LOCAL_API_TOKEN")
            if not user_id or not token:
                raise ValueError(
                    "local authentication requires JOB_HUNTER_LOCAL_USER_ID and "
                    "JOB_HUNTER_LOCAL_API_TOKEN"
                )
            return cls(
                database_url=SecretStr(database_url),
                authentication_mode=mode,
                rules_path=rules_path,
                local_user_id=UUID(user_id),
                local_api_token=SecretStr(token),
            )
        return cls(
            database_url=SecretStr(database_url),
            authentication_mode=mode,
            rules_path=rules_path,
            public_base_url=os.environ.get("JOB_HUNTER_PUBLIC_BASE_URL"),
            oidc_issuer=os.environ.get("JOB_HUNTER_OIDC_ISSUER"),
            oidc_metadata_url=os.environ.get("JOB_HUNTER_OIDC_METADATA_URL"),
            oidc_allowed_hosts=tuple(
                value
                for value in os.environ.get("JOB_HUNTER_OIDC_ALLOWED_HOSTS", "").split(",")
                if value.strip()
            ),
            oidc_client_id=os.environ.get("JOB_HUNTER_OIDC_CLIENT_ID"),
            oidc_client_secret=(
                SecretStr(value)
                if (value := environment_value("JOB_HUNTER_OIDC_CLIENT_SECRET"))
                else None
            ),
            oidc_transaction_key=(
                SecretStr(value)
                if (value := environment_value("JOB_HUNTER_OIDC_TRANSACTION_KEY"))
                else None
            ),
            oidc_allow_registration=os.environ.get(
                "JOB_HUNTER_OIDC_ALLOW_REGISTRATION",
                "false",
            ).casefold()
            in {"1", "true", "yes"},
            oidc_attempt_ttl_seconds=int(
                os.environ.get("JOB_HUNTER_OIDC_ATTEMPT_TTL_SECONDS", "300")
            ),
            oidc_session_ttl_seconds=int(
                os.environ.get("JOB_HUNTER_OIDC_SESSION_TTL_SECONDS", "28800")
            ),
            oidc_http_timeout_seconds=float(
                os.environ.get("JOB_HUNTER_OIDC_HTTP_TIMEOUT_SECONDS", "10")
            ),
            oidc_max_document_bytes=int(
                os.environ.get("JOB_HUNTER_OIDC_MAX_DOCUMENT_BYTES", "262144")
            ),
        )
