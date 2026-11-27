"""Authlib/httpx2 adapter for a constrained OpenID Connect client."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
from typing import Any, cast
from urllib.parse import urlsplit

import httpx2
from authlib.common.errors import AuthlibBaseError
from authlib.integrations.httpx_client import AsyncOAuth2Client
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet, KeySetSerialization
from joserfc.jwt import JWTClaimsRegistry
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from job_hunter.application.oidc_client import (
    OidcClient,
    OidcClientError,
    VerifiedOidcIdentity,
)

_ALLOWED_SIGNING_ALGORITHMS = frozenset(
    {
        "RS256",
        "RS384",
        "RS512",
        "PS256",
        "PS384",
        "PS512",
        "ES256",
        "ES384",
        "ES512",
    }
)


class _ProviderMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str
    response_types_supported: tuple[str, ...]
    code_challenge_methods_supported: tuple[str, ...]
    id_token_signing_alg_values_supported: tuple[str, ...]
    token_endpoint_auth_methods_supported: tuple[str, ...] = ("client_secret_basic",)


class _JwkSetDocument(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)

    keys: list[dict[str, Any]] = Field(min_length=1, max_length=100)


class AuthlibOidcClient(OidcClient):
    """OIDC Authorization Code + PKCE adapter with local token validation."""

    def __init__(
        self,
        *,
        issuer: str,
        metadata_url: str,
        allowed_hosts: tuple[str, ...],
        client_id: str,
        client_secret: SecretStr,
        redirect_uri: str,
        timeout_seconds: float = 10.0,
        max_document_bytes: int = 262_144,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._issuer = issuer
        self._metadata_url = metadata_url
        self._allowed_hosts = frozenset(host.lower().rstrip(".") for host in allowed_hosts)
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri
        self._timeout_seconds = timeout_seconds
        self._max_document_bytes = max_document_bytes
        self._transport = transport
        self._metadata: _ProviderMetadata | None = None
        self._validate_endpoint(metadata_url, "metadata")

    async def create_authorization_url(
        self,
        *,
        state: SecretStr,
        nonce: SecretStr,
        code_verifier: SecretStr,
    ) -> str:
        metadata = await self._provider_metadata()
        async with self._oauth_client() as client:
            authorization_url, returned_state = client.create_authorization_url(
                metadata.authorization_endpoint,
                state=state.get_secret_value(),
                nonce=nonce.get_secret_value(),
                code_verifier=code_verifier.get_secret_value(),
            )
        if not secrets.compare_digest(returned_state, state.get_secret_value()):
            raise OidcClientError("OIDC client returned inconsistent authorization state")
        if not isinstance(authorization_url, str):
            raise OidcClientError("OIDC client returned an invalid authorization URL")
        return authorization_url

    async def exchange_code(
        self,
        *,
        code: SecretStr,
        state: SecretStr,
        nonce: SecretStr,
        code_verifier: SecretStr,
    ) -> VerifiedOidcIdentity:
        metadata = await self._provider_metadata()
        try:
            async with self._oauth_client() as client:
                token = await client.fetch_token(
                    metadata.token_endpoint,
                    code=code.get_secret_value(),
                    state=state.get_secret_value(),
                    code_verifier=code_verifier.get_secret_value(),
                    grant_type="authorization_code",
                )
            id_token = token.get("id_token")
            if not isinstance(id_token, str) or not id_token:
                raise OidcClientError("OIDC token response did not contain an ID token")
            access_token = token.get("access_token")
            if access_token is not None and not isinstance(access_token, str):
                raise OidcClientError("OIDC access token has an invalid type")
            jwks = await self._json_document(metadata.jwks_uri)
            return self._verify_id_token(
                id_token,
                jwks,
                nonce=nonce.get_secret_value(),
                access_token=access_token,
                algorithms=tuple(
                    algorithm
                    for algorithm in metadata.id_token_signing_alg_values_supported
                    if algorithm in _ALLOWED_SIGNING_ALGORITHMS
                ),
            )
        except OidcClientError:
            raise
        except (AuthlibBaseError, httpx2.HTTPError, JoseError, ValueError) as error:
            raise OidcClientError("OIDC authorization response could not be verified") from error

    def _oauth_client(self) -> AsyncOAuth2Client:
        return AsyncOAuth2Client(
            client_id=self._client_id,
            client_secret=self._client_secret.get_secret_value(),
            redirect_uri=self._redirect_uri,
            scope="openid profile",
            code_challenge_method="S256",
            token_endpoint_auth_method="client_secret_basic",
            timeout=self._timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            transport=self._transport,
        )

    async def _provider_metadata(self) -> _ProviderMetadata:
        if self._metadata is not None:
            return self._metadata
        raw = await self._json_document(self._metadata_url)
        try:
            metadata = _ProviderMetadata.model_validate(raw)
        except ValidationError as error:
            raise OidcClientError("OIDC provider metadata is invalid") from error
        if metadata.issuer != self._issuer:
            raise OidcClientError("OIDC provider issuer does not match configuration")
        try:
            for label, endpoint in (
                ("authorization", metadata.authorization_endpoint),
                ("token", metadata.token_endpoint),
                ("JWKS", metadata.jwks_uri),
            ):
                self._validate_endpoint(endpoint, label)
        except ValueError as error:
            raise OidcClientError("OIDC provider metadata contains an unsafe endpoint") from error
        if "code" not in metadata.response_types_supported:
            raise OidcClientError("OIDC provider does not support authorization code")
        if "S256" not in metadata.code_challenge_methods_supported:
            raise OidcClientError("OIDC provider does not advertise PKCE S256")
        if "client_secret_basic" not in metadata.token_endpoint_auth_methods_supported:
            raise OidcClientError("OIDC provider does not support client_secret_basic")
        if not _ALLOWED_SIGNING_ALGORITHMS.intersection(
            metadata.id_token_signing_alg_values_supported
        ):
            raise OidcClientError("OIDC provider has no allowed ID-token signing algorithm")
        self._metadata = metadata
        return metadata

    async def _json_document(self, url: str) -> dict[str, Any]:
        self._validate_endpoint(url, "document")
        try:
            async with (
                httpx2.AsyncClient(
                    timeout=self._timeout_seconds,
                    follow_redirects=False,
                    trust_env=False,
                    transport=self._transport,
                ) as client,
                client.stream(
                    "GET",
                    url,
                    headers={"Accept": "application/json"},
                ) as response,
            ):
                response.raise_for_status()
                media_type = response.headers.get("content-type", "").split(";", maxsplit=1)[0]
                if media_type != "application/json" and not media_type.endswith("+json"):
                    raise OidcClientError("OIDC document has an invalid content type")
                content_length = response.headers.get("content-length")
                if content_length is not None and int(content_length) > self._max_document_bytes:
                    raise OidcClientError("OIDC document exceeds the configured size limit")
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > self._max_document_bytes:
                        raise OidcClientError("OIDC document exceeds the configured size limit")
            raw = json.loads(content)
        except OidcClientError:
            raise
        except (httpx2.HTTPError, UnicodeError, json.JSONDecodeError, ValueError) as error:
            raise OidcClientError("OIDC document could not be loaded") from error
        if not isinstance(raw, dict):
            raise OidcClientError("OIDC document must be a JSON object")
        return raw

    def _validate_endpoint(self, value: str, label: str) -> None:
        parsed = urlsplit(value)
        hostname = parsed.hostname.lower().rstrip(".") if parsed.hostname else None
        if parsed.scheme != "https" or hostname is None:
            raise ValueError(f"OIDC {label} endpoint must be an absolute HTTPS URL")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError(f"OIDC {label} endpoint must not contain credentials")
        if parsed.fragment:
            raise ValueError(f"OIDC {label} endpoint must not contain a fragment")
        if hostname not in self._allowed_hosts:
            raise ValueError(f"OIDC {label} endpoint host is not allowed")

    def _verify_id_token(
        self,
        encoded_token: str,
        raw_jwks: dict[str, Any],
        *,
        nonce: str,
        access_token: str | None,
        algorithms: tuple[str, ...],
    ) -> VerifiedOidcIdentity:
        try:
            jwks_document = _JwkSetDocument.model_validate(raw_jwks)
            key_set = KeySet.import_key_set(cast(KeySetSerialization, jwks_document.model_dump()))
            token = jwt.decode(encoded_token, key_set, algorithms=algorithms)
            claims = token.claims
            JWTClaimsRegistry(
                leeway=60,
                iss={"essential": True, "value": self._issuer},
                sub={"essential": True},
                aud={"essential": True, "value": self._client_id},
                exp={"essential": True},
                iat={"essential": True},
            ).validate(claims)
            token_nonce = claims.get("nonce")
            if not isinstance(token_nonce, str) or not secrets.compare_digest(token_nonce, nonce):
                raise OidcClientError("OIDC ID-token nonce does not match")
            self._validate_authorized_party(claims)
            self._validate_access_token_hash(token.header, claims, access_token)
            subject = claims.get("sub")
            if not isinstance(subject, str) or not subject or len(subject) > 512:
                raise OidcClientError("OIDC ID-token subject is invalid")
            display_name = claims.get("name")
            if display_name is not None and (
                not isinstance(display_name, str)
                or not display_name.strip()
                or len(display_name) > 256
            ):
                display_name = None
            return VerifiedOidcIdentity(
                issuer=self._issuer,
                subject=subject,
                display_name=display_name,
            )
        except OidcClientError:
            raise
        except (JoseError, ValidationError, ValueError, TypeError) as error:
            raise OidcClientError("OIDC ID token could not be verified") from error

    def _validate_authorized_party(self, claims: dict[str, Any]) -> None:
        audience = claims.get("aud")
        authorized_party = claims.get("azp")
        if isinstance(audience, list) and len(audience) > 1 and authorized_party is None:
            raise OidcClientError("OIDC ID token with multiple audiences requires azp")
        if authorized_party is not None and authorized_party != self._client_id:
            raise OidcClientError("OIDC ID-token authorized party does not match")

    def _validate_access_token_hash(
        self,
        header: dict[str, Any],
        claims: dict[str, Any],
        access_token: str | None,
    ) -> None:
        expected_hash = claims.get("at_hash")
        if expected_hash is None:
            return
        algorithm = header.get("alg")
        if not isinstance(expected_hash, str) or not isinstance(algorithm, str):
            raise OidcClientError("OIDC access-token hash claim is invalid")
        if access_token is None:
            raise OidcClientError("OIDC access-token hash cannot be checked")
        digest_name = {"256": "sha256", "384": "sha384", "512": "sha512"}.get(algorithm[-3:])
        if digest_name is None:
            raise OidcClientError("OIDC signing algorithm has no supported hash")
        digest = hashlib.new(digest_name, access_token.encode("ascii")).digest()
        calculated_hash = base64.urlsafe_b64encode(digest[: len(digest) // 2]).rstrip(b"=")
        if not secrets.compare_digest(calculated_hash.decode("ascii"), expected_hash):
            raise OidcClientError("OIDC access-token hash does not match")
