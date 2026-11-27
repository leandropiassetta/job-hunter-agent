"""Mounted-secret environment loading tests."""

from pathlib import Path

import pytest

from job_hunter.config.environment import environment_value


def test_environment_value_reads_direct_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXAMPLE_SECRET", "direct-value")

    assert environment_value("EXAMPLE_SECRET", required=True) == "direct-value"


def test_environment_value_reads_secret_file_and_removes_one_newline(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secret_file = tmp_path / "secret"
    secret_file.write_bytes(b"mounted-value\n")
    monkeypatch.setenv("EXAMPLE_SECRET_FILE", str(secret_file))

    assert environment_value("EXAMPLE_SECRET", required=True) == "mounted-value"


def test_environment_value_rejects_ambiguous_configuration(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secret_file = tmp_path / "secret"
    secret_file.write_text("mounted-value", encoding="utf-8")
    monkeypatch.setenv("EXAMPLE_SECRET", "direct-value")
    monkeypatch.setenv("EXAMPLE_SECRET_FILE", str(secret_file))

    with pytest.raises(ValueError, match="cannot be configured together"):
        environment_value("EXAMPLE_SECRET")


def test_environment_value_rejects_missing_required_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("EXAMPLE_SECRET", raising=False)
    monkeypatch.delenv("EXAMPLE_SECRET_FILE", raising=False)

    with pytest.raises(ValueError, match="missing required setting"):
        environment_value("EXAMPLE_SECRET", required=True)


def test_environment_value_bounds_secret_file_reads(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secret_file = tmp_path / "secret"
    secret_file.write_bytes(b"x" * 16_385)
    monkeypatch.setenv("EXAMPLE_SECRET_FILE", str(secret_file))

    with pytest.raises(ValueError, match="exceeds the size limit"):
        environment_value("EXAMPLE_SECRET")


def test_environment_value_does_not_expose_secret_file_path(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    missing_file = tmp_path / "private-secret-name"
    monkeypatch.setenv("EXAMPLE_SECRET_FILE", str(missing_file))

    with pytest.raises(ValueError) as error:
        environment_value("EXAMPLE_SECRET")

    assert str(missing_file) not in str(error.value)
    assert error.value.__cause__ is None


def test_environment_value_suppresses_invalid_secret_bytes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    secret_file = tmp_path / "secret"
    secret_file.write_bytes(b"private-prefix-\xff-private-suffix")
    monkeypatch.setenv("EXAMPLE_SECRET_FILE", str(secret_file))

    with pytest.raises(ValueError, match="must contain UTF-8 text") as error:
        environment_value("EXAMPLE_SECRET")

    assert error.value.__cause__ is None
