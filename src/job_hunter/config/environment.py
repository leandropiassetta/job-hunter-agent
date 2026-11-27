"""Environment loading with mutually exclusive mounted-secret files."""

from __future__ import annotations

import os
from pathlib import Path

_MAX_SECRET_FILE_BYTES = 16_384


def environment_value(
    name: str,
    *,
    required: bool = False,
) -> str | None:
    """Read `NAME` or `NAME_FILE` without exposing file contents in errors."""

    direct_value = os.environ.get(name)
    file_reference = os.environ.get(f"{name}_FILE")
    if direct_value is not None and file_reference is not None:
        raise ValueError(f"{name} and {name}_FILE cannot be configured together")

    value = direct_value
    if file_reference is not None:
        if not file_reference.strip():
            raise ValueError(f"{name}_FILE must not be empty")
        try:
            secret_path = Path(file_reference)
            with secret_path.open("rb") as secret_file:
                payload = secret_file.read(_MAX_SECRET_FILE_BYTES + 1)
        except OSError:
            raise ValueError(f"{name}_FILE could not be read") from None
        if len(payload) > _MAX_SECRET_FILE_BYTES:
            raise ValueError(f"{name}_FILE exceeds the size limit")
        try:
            value = payload.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"{name}_FILE must contain UTF-8 text") from None
        if value.endswith("\r\n"):
            value = value[:-2]
        elif value.endswith("\n"):
            value = value[:-1]

    if value is not None and "\x00" in value:
        raise ValueError(f"{name} must not contain NUL characters")
    if required and not value:
        raise ValueError(f"missing required setting: {name} or {name}_FILE")
    return value
