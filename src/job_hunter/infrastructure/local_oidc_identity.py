"""Safe local-file input for an administrator-approved OIDC subject."""

from pathlib import Path

MAX_OIDC_SUBJECT_BYTES = 2048


class LocalOidcSubjectError(ValueError):
    """A local OIDC subject file could not be safely consumed."""


def load_local_oidc_subject(path: Path, *, allowed_root: Path) -> str:
    root = allowed_root.resolve()
    candidate = path.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise LocalOidcSubjectError(
            "OIDC subject file must remain inside the allowed root"
        ) from error
    try:
        with candidate.open("rb") as source:
            payload = source.read(MAX_OIDC_SUBJECT_BYTES + 1)
    except FileNotFoundError as error:
        raise LocalOidcSubjectError("OIDC subject file was not found") from error
    except OSError as error:
        raise LocalOidcSubjectError("OIDC subject file could not be read") from error
    if len(payload) > MAX_OIDC_SUBJECT_BYTES:
        raise LocalOidcSubjectError("OIDC subject file exceeds the size limit")
    try:
        subject = payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise LocalOidcSubjectError("OIDC subject file must contain UTF-8 text") from error
    if subject.endswith("\r\n"):
        subject = subject[:-2]
    elif subject.endswith("\n"):
        subject = subject[:-1]
    if not subject or subject != subject.strip() or "\n" in subject or "\r" in subject:
        raise LocalOidcSubjectError("OIDC subject file must contain exactly one non-empty value")
    return subject
