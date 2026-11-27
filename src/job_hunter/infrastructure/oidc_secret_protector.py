"""Authenticated encryption for short-lived OIDC state secrets."""

import json

from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr, ValidationError

from job_hunter.application.oidc_authorization import (
    OidcAuthorizationSecrets,
    OidcSecretProtector,
)


class FernetOidcSecretProtector(OidcSecretProtector):
    def __init__(self, key: SecretStr) -> None:
        try:
            self._fernet = Fernet(key.get_secret_value().encode("ascii"))
        except (ValueError, UnicodeEncodeError) as error:
            raise ValueError("OIDC transaction key must be a valid Fernet key") from error

    def protect(self, secrets: OidcAuthorizationSecrets) -> str:
        payload = json.dumps(
            {
                "nonce": secrets.nonce.get_secret_value(),
                "code_verifier": secrets.code_verifier.get_secret_value(),
            },
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        return self._fernet.encrypt(payload).decode("ascii")

    def reveal(self, protected: str) -> OidcAuthorizationSecrets:
        try:
            decrypted = self._fernet.decrypt(protected.encode("ascii"))
            raw = json.loads(decrypted)
            if not isinstance(raw, dict):
                raise ValueError("protected OIDC payload must be an object")
            return OidcAuthorizationSecrets.model_validate(raw)
        except (InvalidToken, UnicodeError, json.JSONDecodeError, ValidationError) as error:
            raise ValueError("protected OIDC payload is invalid") from error
