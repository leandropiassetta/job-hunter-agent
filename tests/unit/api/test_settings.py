"""Authentication configuration validation tests."""

from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr, ValidationError

from job_hunter.api.settings import ApiSettings, AuthenticationMode


def test_local_mode_requires_only_local_credentials() -> None:
    settings = ApiSettings(
        database_url=SecretStr("postgresql+psycopg://example.invalid/job_hunter"),
        local_user_id=uuid4(),
        local_api_token=SecretStr("fictitious-local-token-value"),
    )

    assert settings.authentication_mode is AuthenticationMode.LOCAL
    assert "testserver" in settings.trusted_hosts
    assert "example.invalid" not in repr(settings)


def test_local_mode_reads_sensitive_settings_from_files(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    database_secret = tmp_path / "database-url"
    token_secret = tmp_path / "local-token"
    database_secret.write_text(
        "postgresql+psycopg://fictitious:private@example.invalid/job_hunter\n",
        encoding="utf-8",
    )
    token_secret.write_text("fictitious-local-token-value\n", encoding="utf-8")
    monkeypatch.setenv("JOB_HUNTER_DATABASE_URL_FILE", str(database_secret))
    monkeypatch.setenv("JOB_HUNTER_LOCAL_API_TOKEN_FILE", str(token_secret))
    monkeypatch.setenv("JOB_HUNTER_LOCAL_USER_ID", str(uuid4()))
    monkeypatch.delenv("JOB_HUNTER_DATABASE_URL", raising=False)
    monkeypatch.delenv("JOB_HUNTER_LOCAL_API_TOKEN", raising=False)

    settings = ApiSettings.from_environment()

    assert settings.database_url.get_secret_value().endswith("/job_hunter")
    assert settings.local_api_token is not None
    assert settings.local_api_token.get_secret_value() == "fictitious-local-token-value"


def test_oidc_mode_requires_explicit_public_origin_and_allowed_metadata_host() -> None:
    settings = ApiSettings(
        database_url=SecretStr("postgresql+psycopg://example.invalid/job_hunter"),
        authentication_mode=AuthenticationMode.OIDC,
        public_base_url="https://jobs.example.test/",
        oidc_issuer="https://identity.example.test",
        oidc_metadata_url="https://identity.example.test/.well-known/openid-configuration",
        oidc_allowed_hosts=("identity.example.test",),
        oidc_client_id="job-hunter-test",
        oidc_client_secret=SecretStr("fictitious-client-secret"),
        oidc_transaction_key=SecretStr(Fernet.generate_key().decode("ascii")),
    )

    assert settings.public_base_url == "https://jobs.example.test"
    assert settings.callback_url == "https://jobs.example.test/auth/callback"
    assert settings.trusted_hosts == ("jobs.example.test",)
    assert not settings.oidc_allow_registration


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("public_base_url", "http://jobs.example.test"),
        ("public_base_url", "https://jobs.example.test/untrusted-path"),
        ("oidc_metadata_url", "https://metadata.attacker.test/configuration"),
    ],
)
def test_oidc_mode_rejects_insecure_or_unapproved_urls(field: str, value: str) -> None:
    values = {
        "database_url": "postgresql+psycopg://example.invalid/job_hunter",
        "authentication_mode": AuthenticationMode.OIDC,
        "public_base_url": "https://jobs.example.test",
        "oidc_issuer": "https://identity.example.test",
        "oidc_metadata_url": "https://identity.example.test/.well-known/openid-configuration",
        "oidc_allowed_hosts": ("identity.example.test",),
        "oidc_client_id": "job-hunter-test",
        "oidc_client_secret": SecretStr("fictitious-client-secret"),
        "oidc_transaction_key": SecretStr(Fernet.generate_key().decode("ascii")),
    }
    values[field] = value

    with pytest.raises(ValidationError):
        ApiSettings.model_validate(values)
