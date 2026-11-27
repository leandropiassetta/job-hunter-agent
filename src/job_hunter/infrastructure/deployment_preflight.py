"""Bounded, non-authenticated checks for a private OIDC deployment."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

_CODE_CHALLENGE_PATTERN = re.compile(r"^[A-Za-z0-9._~-]{43,128}$")
_REQUIRED_CSP_DIRECTIVES = (
    "default-src 'self'",
    "frame-ancestors 'none'",
    "object-src 'none'",
)


class PrivateDeploymentPreflightCommand(BaseModel):
    """Validated operator input for a read-only public deployment preflight."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    public_base_url: str
    expected_authorization_host: str
    timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    max_response_bytes: int = Field(default=65_536, ge=4096, le=1_048_576)

    @field_validator("public_base_url")
    @classmethod
    def valid_public_base_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or parsed.hostname is None:
            raise ValueError("public base URL must be an absolute HTTPS URL")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("public base URL must not contain credentials")
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError("public base URL must contain only an origin")
        return value.rstrip("/")

    @field_validator("expected_authorization_host")
    @classmethod
    def valid_authorization_host(cls, value: str) -> str:
        candidate = value.lower().rstrip(".")
        parsed = urlsplit(f"https://{candidate}")
        if (
            parsed.hostname is None
            or parsed.hostname != candidate
            or parsed.port is not None
            or "/" in candidate
            or "@" in candidate
        ):
            raise ValueError("expected authorization host must be a hostname only")
        return candidate

    @property
    def public_host(self) -> str:
        hostname = urlsplit(self.public_base_url).hostname
        assert hostname is not None
        return hostname.lower().rstrip(".")

    @property
    def callback_url(self) -> str:
        return f"{self.public_base_url}/auth/callback"


class PrivateDeploymentPreflightResult(BaseModel):
    """Non-sensitive evidence emitted after every automated check succeeds."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    checked_at: AwareDatetime
    public_host: str
    authorization_host: str
    checks: tuple[str, ...]


class DeploymentPreflightError(RuntimeError):
    """A stable failure code that never includes redirect or response payloads."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class _ObservedResponse(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    status_code: int
    headers: httpx.Headers
    content: bytes


class PrivateDeploymentPreflightVerifier:
    """Verify public, non-destructive deployment contracts without following redirects."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._transport = transport
        self._clock = clock or (lambda: datetime.now(UTC))

    def verify(
        self,
        command: PrivateDeploymentPreflightCommand,
    ) -> PrivateDeploymentPreflightResult:
        with httpx.Client(
            base_url=f"{command.public_base_url}/",
            follow_redirects=False,
            timeout=command.timeout_seconds,
            transport=self._transport,
            trust_env=False,
            headers={"Accept": "application/json", "User-Agent": "job-hunter-preflight/1"},
        ) as client:
            health = self._get(client, "api/health", command.max_response_bytes)
            self._require_json(health, 200, {"status": "ok"}, "health")
            self._require_security_headers(health.headers)

            readiness = self._get(client, "api/ready", command.max_response_bytes)
            self._require_json(readiness, 200, {"status": "ready"}, "readiness")

            auth_config = self._get(
                client,
                "api/v1/auth/config",
                command.max_response_bytes,
            )
            self._require_json(auth_config, 200, {"mode": "oidc"}, "auth_mode")

            anonymous_session = self._get(
                client,
                "api/v1/session",
                command.max_response_bytes,
            )
            if anonymous_session.status_code != 401:
                raise DeploymentPreflightError("anonymous_session_not_rejected")

            login = self._get(client, "auth/login", command.max_response_bytes)
            self._require_authorization_redirect(login, command)

        return PrivateDeploymentPreflightResult(
            checked_at=self._clock(),
            public_host=command.public_host,
            authorization_host=command.expected_authorization_host,
            checks=(
                "https_health",
                "security_headers",
                "database_readiness",
                "oidc_mode",
                "anonymous_session_rejected",
                "oidc_authorization_redirect",
                "oidc_pkce_s256",
            ),
        )

    @staticmethod
    def _get(
        client: httpx.Client,
        path: str,
        max_response_bytes: int,
    ) -> _ObservedResponse:
        try:
            with client.stream("GET", path) as response:
                payload = bytearray()
                for chunk in response.iter_bytes():
                    payload.extend(chunk)
                    if len(payload) > max_response_bytes:
                        raise DeploymentPreflightError("response_too_large")
                return _ObservedResponse(
                    status_code=response.status_code,
                    headers=response.headers,
                    content=bytes(payload),
                )
        except DeploymentPreflightError:
            raise
        except httpx.HTTPError:
            raise DeploymentPreflightError("request_failed") from None

    @staticmethod
    def _require_json(
        response: _ObservedResponse,
        expected_status: int,
        expected_payload: dict[str, str],
        check_name: str,
    ) -> None:
        if response.status_code != expected_status:
            raise DeploymentPreflightError(f"{check_name}_status_invalid")
        if response.headers.get("Content-Type", "").split(";", maxsplit=1)[0].casefold() != (
            "application/json"
        ):
            raise DeploymentPreflightError(f"{check_name}_content_type_invalid")
        try:
            payload = json.loads(response.content)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise DeploymentPreflightError(f"{check_name}_payload_invalid") from None
        if payload != expected_payload:
            raise DeploymentPreflightError(f"{check_name}_payload_invalid")

    @staticmethod
    def _require_security_headers(headers: httpx.Headers) -> None:
        cache_control = {
            directive.strip().casefold()
            for directive in headers.get("Cache-Control", "").split(",")
        }
        content_security_policy = headers.get("Content-Security-Policy", "")
        hsts = headers.get("Strict-Transport-Security", "")
        try:
            hsts_max_age = int(hsts.split(";", maxsplit=1)[0].removeprefix("max-age="))
        except ValueError:
            hsts_max_age = 0
        if (
            "no-store" not in cache_control
            or headers.get("X-Content-Type-Options", "").casefold() != "nosniff"
            or headers.get("X-Frame-Options", "").casefold() != "deny"
            or headers.get("Referrer-Policy", "").casefold() != "no-referrer"
            or hsts_max_age < 31_536_000
            or any(
                directive not in content_security_policy for directive in _REQUIRED_CSP_DIRECTIVES
            )
        ):
            raise DeploymentPreflightError("security_headers_invalid")

    @staticmethod
    def _require_authorization_redirect(
        response: _ObservedResponse,
        command: PrivateDeploymentPreflightCommand,
    ) -> None:
        if response.status_code != 303:
            raise DeploymentPreflightError("authorization_redirect_status_invalid")
        if "Set-Cookie" in response.headers:
            raise DeploymentPreflightError("authorization_redirect_cookie_unexpected")
        location = response.headers.get("Location")
        if location is None:
            raise DeploymentPreflightError("authorization_redirect_missing")
        parsed = urlsplit(location)
        authorization_host = parsed.hostname.lower().rstrip(".") if parsed.hostname else None
        if (
            parsed.scheme != "https"
            or authorization_host != command.expected_authorization_host
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise DeploymentPreflightError("authorization_redirect_destination_invalid")
        try:
            parameters = parse_qs(
                parsed.query,
                keep_blank_values=True,
                strict_parsing=True,
                max_num_fields=32,
            )
        except ValueError:
            raise DeploymentPreflightError("authorization_request_invalid") from None

        def single_value(name: str) -> str | None:
            values = parameters.get(name)
            return values[0] if values is not None and len(values) == 1 else None

        state = single_value("state")
        nonce = single_value("nonce")
        challenge = single_value("code_challenge")
        scope = single_value("scope")
        if (
            single_value("response_type") != "code"
            or single_value("redirect_uri") != command.callback_url
            or single_value("code_challenge_method") != "S256"
            or single_value("client_id") in {None, ""}
            or scope is None
            or "openid" not in scope.split()
            or state is None
            or not 32 <= len(state) <= 256
            or nonce is None
            or len(nonce) < 32
            or challenge is None
            or _CODE_CHALLENGE_PATTERN.fullmatch(challenge) is None
        ):
            raise DeploymentPreflightError("authorization_request_invalid")
