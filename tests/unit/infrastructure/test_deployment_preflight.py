"""Tests for bounded, non-sensitive private deployment preflight checks."""

from datetime import UTC, datetime
from urllib.parse import urlencode

import httpx
import pytest
from pydantic import ValidationError

from job_hunter.infrastructure.deployment_preflight import (
    DeploymentPreflightError,
    PrivateDeploymentPreflightCommand,
    PrivateDeploymentPreflightVerifier,
)

_NOW = datetime(2026, 9, 24, 18, 0, tzinfo=UTC)
_BASE_URL = "https://jobs.example.test"
_AUTHORIZATION_HOST = "identity.example.test"
_SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": ("default-src 'self'; frame-ancestors 'none'; object-src 'none'"),
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def _authorization_location(*, host: str = _AUTHORIZATION_HOST) -> str:
    return f"https://{host}/authorize?" + urlencode(
        {
            "client_id": "fictitious-client",
            "code_challenge": "a" * 43,
            "code_challenge_method": "S256",
            "nonce": "n" * 43,
            "redirect_uri": f"{_BASE_URL}/auth/callback",
            "response_type": "code",
            "scope": "openid profile",
            "state": "s" * 43,
        }
    )


def _transport(
    *,
    authorization_host: str = _AUTHORIZATION_HOST,
    security_headers: dict[str, str] | None = None,
) -> httpx.MockTransport:
    response_headers = security_headers if security_headers is not None else _SECURITY_HEADERS

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/health":
            return httpx.Response(200, json={"status": "ok"}, headers=response_headers)
        if request.url.path == "/api/ready":
            return httpx.Response(200, json={"status": "ready"})
        if request.url.path == "/api/v1/auth/config":
            return httpx.Response(200, json={"mode": "oidc"})
        if request.url.path == "/api/v1/session":
            return httpx.Response(401, json={"detail": "authentication required"})
        if request.url.path == "/auth/login":
            return httpx.Response(
                303,
                headers={"Location": _authorization_location(host=authorization_host)},
            )
        raise AssertionError(f"unexpected path: {request.url.path}")

    return httpx.MockTransport(handler)


def _command() -> PrivateDeploymentPreflightCommand:
    return PrivateDeploymentPreflightCommand(
        public_base_url=_BASE_URL,
        expected_authorization_host=_AUTHORIZATION_HOST,
    )


def test_preflight_verifies_public_runtime_and_oidc_initiation() -> None:
    result = PrivateDeploymentPreflightVerifier(
        transport=_transport(),
        clock=lambda: _NOW,
    ).verify(_command())

    assert result.checked_at == _NOW
    assert result.public_host == "jobs.example.test"
    assert result.authorization_host == _AUTHORIZATION_HOST
    assert result.checks == (
        "https_health",
        "security_headers",
        "database_readiness",
        "oidc_mode",
        "anonymous_session_rejected",
        "oidc_authorization_redirect",
        "oidc_pkce_s256",
    )


def test_preflight_rejects_insecure_public_origin() -> None:
    with pytest.raises(ValidationError, match="absolute HTTPS"):
        PrivateDeploymentPreflightCommand(
            public_base_url="http://jobs.example.test",
            expected_authorization_host=_AUTHORIZATION_HOST,
        )


def test_preflight_rejects_missing_security_headers() -> None:
    verifier = PrivateDeploymentPreflightVerifier(
        transport=_transport(security_headers={"Cache-Control": "no-store"}),
    )

    with pytest.raises(DeploymentPreflightError) as captured:
        verifier.verify(_command())

    assert captured.value.code == "security_headers_invalid"


def test_preflight_rejects_unexpected_authorization_destination() -> None:
    verifier = PrivateDeploymentPreflightVerifier(
        transport=_transport(authorization_host="unexpected.example.test"),
    )

    with pytest.raises(DeploymentPreflightError) as captured:
        verifier.verify(_command())

    assert captured.value.code == "authorization_redirect_destination_invalid"


def test_preflight_bounds_response_payloads() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * 4097)

    verifier = PrivateDeploymentPreflightVerifier(transport=httpx.MockTransport(handler))
    command = _command().model_copy(update={"max_response_bytes": 4096})

    with pytest.raises(DeploymentPreflightError) as captured:
        verifier.verify(command)

    assert captured.value.code == "response_too_large"
