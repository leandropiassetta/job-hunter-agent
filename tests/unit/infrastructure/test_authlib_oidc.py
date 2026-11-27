"""Contract tests for the constrained Authlib OIDC adapter."""

import asyncio
import base64
import hashlib
import time
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from joserfc import jwt
from joserfc.jwk import RSAKey
from pydantic import SecretStr

from job_hunter.application.oidc_client import OidcClientError
from job_hunter.infrastructure.authlib_oidc import AuthlibOidcClient

_ISSUER = "https://identity.example.test"
_METADATA_URL = f"{_ISSUER}/.well-known/openid-configuration"
_REDIRECT_URI = "https://jobs.example.test/auth/callback"
_STATE = SecretStr("state-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
_NONCE = SecretStr("nonce-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
_VERIFIER = SecretStr("verifier-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")


def _metadata(*, issuer: str = _ISSUER) -> dict[str, object]:
    return {
        "issuer": issuer,
        "authorization_endpoint": f"{_ISSUER}/authorize",
        "token_endpoint": f"{_ISSUER}/token",
        "jwks_uri": f"{_ISSUER}/jwks",
        "response_types_supported": ["code"],
        "code_challenge_methods_supported": ["S256"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "token_endpoint_auth_methods_supported": ["client_secret_basic"],
    }


def test_authorization_and_code_exchange_validate_pkce_and_id_token() -> None:
    key = RSAKey.generate_key(auto_kid=True)
    now = int(time.time())
    id_token = jwt.encode(
        {"alg": "RS256", "kid": key.kid},
        {
            "iss": _ISSUER,
            "sub": "fictitious-provider-subject",
            "aud": "job-hunter-test",
            "exp": now + 300,
            "iat": now,
            "nonce": _NONCE.get_secret_value(),
            "name": "Pessoa Ficticia",
        },
        key,
    )

    def provider(request: httpx2.Request) -> httpx2.Response:
        if str(request.url) == _METADATA_URL:
            return httpx2.Response(200, json=_metadata())
        if request.url.path == "/jwks":
            return httpx2.Response(200, json={"keys": [key.as_dict(private=False)]})
        if request.url.path == "/token":
            assert request.headers["authorization"].startswith("Basic ")
            return httpx2.Response(
                200,
                json={
                    "access_token": "fictitious-access-token",
                    "token_type": "Bearer",
                    "id_token": id_token,
                },
            )
        return httpx2.Response(404)

    client = AuthlibOidcClient(
        issuer=_ISSUER,
        metadata_url=_METADATA_URL,
        allowed_hosts=("identity.example.test",),
        client_id="job-hunter-test",
        client_secret=SecretStr("fictitious-client-secret"),
        redirect_uri=_REDIRECT_URI,
        transport=httpx2.MockTransport(provider),
    )

    authorization_url = asyncio.run(
        client.create_authorization_url(
            state=_STATE,
            nonce=_NONCE,
            code_verifier=_VERIFIER,
        )
    )
    query = parse_qs(urlsplit(authorization_url).query)
    expected_challenge = (
        base64.urlsafe_b64encode(
            hashlib.sha256(_VERIFIER.get_secret_value().encode("ascii")).digest()
        )
        .rstrip(b"=")
        .decode("ascii")
    )
    assert query["state"] == [_STATE.get_secret_value()]
    assert query["nonce"] == [_NONCE.get_secret_value()]
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == [expected_challenge]

    identity = asyncio.run(
        client.exchange_code(
            code=SecretStr("fictitious-authorization-code"),
            state=_STATE,
            nonce=_NONCE,
            code_verifier=_VERIFIER,
        )
    )
    assert identity.issuer == _ISSUER
    assert identity.subject == "fictitious-provider-subject"
    assert identity.display_name == "Pessoa Ficticia"


def test_provider_metadata_rejects_issuer_mismatch() -> None:
    def provider(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=_metadata(issuer="https://attacker.example.test"))

    client = AuthlibOidcClient(
        issuer=_ISSUER,
        metadata_url=_METADATA_URL,
        allowed_hosts=("identity.example.test",),
        client_id="job-hunter-test",
        client_secret=SecretStr("fictitious-client-secret"),
        redirect_uri=_REDIRECT_URI,
        transport=httpx2.MockTransport(provider),
    )

    with pytest.raises(OidcClientError, match="issuer"):
        asyncio.run(
            client.create_authorization_url(
                state=_STATE,
                nonce=_NONCE,
                code_verifier=_VERIFIER,
            )
        )


def test_provider_metadata_rejects_endpoint_outside_allowlist() -> None:
    metadata = _metadata()
    metadata["jwks_uri"] = "https://attacker.example.test/jwks"

    def provider(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=metadata)

    client = AuthlibOidcClient(
        issuer=_ISSUER,
        metadata_url=_METADATA_URL,
        allowed_hosts=("identity.example.test",),
        client_id="job-hunter-test",
        client_secret=SecretStr("fictitious-client-secret"),
        redirect_uri=_REDIRECT_URI,
        transport=httpx2.MockTransport(provider),
    )

    with pytest.raises(OidcClientError, match="unsafe endpoint"):
        asyncio.run(
            client.create_authorization_url(
                state=_STATE,
                nonce=_NONCE,
                code_verifier=_VERIFIER,
            )
        )
