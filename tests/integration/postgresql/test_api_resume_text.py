"""Resume text extraction endpoint (ADR-0025), against PostgreSQL."""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, MetaData, func, select

from job_hunter.api import create_app
from job_hunter.api.authentication import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from job_hunter.api.schemas import MAX_RESUME_BASE64_CHARACTERS, MAX_RESUME_TEXT_REQUEST_BYTES
from job_hunter.application.identity import IdentityService, SignInExternalIdentityCommand
from job_hunter.infrastructure import resume_document
from job_hunter.infrastructure.database import SqlAlchemyIdentityUnitOfWorkFactory
from job_hunter.infrastructure.resume_document import (
    DOCX_MEDIA_TYPE,
    MAX_RESUME_DOCUMENT_BYTES,
    PDF_MEDIA_TYPE,
)
from tests.integration.postgresql.test_api_json_endpoints import (
    _ORIGIN,
    _auth,
    _local_settings,
    _oidc_settings,
    _profile,
)
from tests.resume_documents import docx, docx_of_size, paragraphs_xml, pdf

pytestmark = pytest.mark.postgresql

_PATH = "/api/v1/profile/resume-text"
_MARKER = "FICTITIOUSMARKERQ"


def _body(media_type: str, document: bytes) -> dict[str, str]:
    return {"media_type": media_type, "content_base64": base64.b64encode(document).decode()}


def _row_counts(engine: Engine) -> dict[str, int]:
    metadata = MetaData()
    metadata.reflect(bind=engine)
    with engine.connect() as connection:
        return {
            name: connection.execute(select(func.count()).select_from(table)).scalar_one()
            for name, table in sorted(metadata.tables.items())
        }


def test_extraction_returns_the_text_and_writes_nothing(postgresql_engine: Engine) -> None:
    before = _row_counts(postgresql_engine)
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        from_pdf = client.post(
            _PATH, headers=_auth(), json=_body(PDF_MEDIA_TYPE, pdf([["Pessoa Ficticia"]]))
        )
        from_docx = client.post(
            _PATH,
            headers=_auth(),
            json=_body(DOCX_MEDIA_TYPE, docx(paragraphs_xml(["Pessoa Ficticia", "Python"]))),
        )
        unauthenticated = client.post(_PATH, json=_body(PDF_MEDIA_TYPE, pdf([["Pessoa Ficticia"]])))
    after = _row_counts(postgresql_engine)

    assert from_pdf.status_code == 200, from_pdf.text
    assert from_pdf.json() == {
        "media_type": PDF_MEDIA_TYPE,
        "text": "Pessoa Ficticia",
        "page_count": 1,
    }
    assert from_docx.json() == {
        "media_type": DOCX_MEDIA_TYPE,
        "text": "Pessoa Ficticia\nPython",
        "page_count": None,
    }
    assert unauthenticated.status_code == 401
    assert after == before


def test_refusals_have_fixed_details_without_document_content(
    postgresql_engine: Engine,
) -> None:
    secret_docx = docx(paragraphs_xml([_MARKER]), extra=[("word/vbaProject.bin", _MARKER.encode())])
    cases = [
        (_body(DOCX_MEDIA_TYPE, secret_docx), 422, "documento com macros nao e aceito"),
        (_body(PDF_MEDIA_TYPE, _MARKER.encode()), 422, "formato nao suportado; envie PDF ou DOCX"),
        (
            _body(DOCX_MEDIA_TYPE, pdf([[_MARKER]])),
            422,
            "o conteudo nao corresponde ao tipo informado",
        ),
        (
            {"media_type": PDF_MEDIA_TYPE, "content_base64": f"{_MARKER}!!"},
            422,
            "conteudo do documento invalido",
        ),
        (
            _body(DOCX_MEDIA_TYPE, docx_of_size(MAX_RESUME_DOCUMENT_BYTES + 1, [_MARKER])),
            413,
            "documento acima do tamanho maximo",
        ),
    ]
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        responses = [client.post(_PATH, headers=_auth(), json=body) for body, _, _ in cases]

    for response, (_, status_code, detail) in zip(responses, cases, strict=True):
        assert (response.status_code, response.json()) == (status_code, {"detail": detail})
        assert _MARKER not in response.text


def test_validation_errors_never_echo_the_submitted_content(
    postgresql_engine: Engine,
) -> None:
    too_long = "QUFB" * (MAX_RESUME_BASE64_CHARACTERS // 4) + _MARKER
    bodies: list[dict[str, Any]] = [
        {"media_type": PDF_MEDIA_TYPE, "content_base64": [_MARKER]},
        {"media_type": PDF_MEDIA_TYPE, "content_base64": too_long},
        {"media_type": f"{_MARKER}/type", "content_base64": "QUFB"},
        {"media_type": PDF_MEDIA_TYPE, "content_base64": "QUFB", "note": _MARKER},
        {"media_type": PDF_MEDIA_TYPE},
    ]
    profile = _profile()
    profile["resume"]["location"]["country_code"] = _MARKER
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        responses = [client.post(_PATH, headers=_auth(), json=body) for body in bodies]
        responses.append(client.put("/api/v1/profile", headers=_auth(), json=profile))
        responses.append(
            client.post(
                _PATH,
                headers={**_auth(), "Content-Type": "application/json"},
                content=f'{{"media_type": "{_MARKER}'.encode(),
            )
        )

    for response in responses:
        assert response.status_code == 422, response.text
        assert _MARKER not in response.text
        for item in response.json()["detail"]:
            assert set(item) == {"loc", "msg", "type"}


def _chunks(content: bytes, size: int = 64 * 1024) -> Iterator[bytes]:
    for start in range(0, len(content), size):
        yield content[start : start + size]


def test_the_largest_request_body_is_accepted_and_the_next_byte_refused(
    postgresql_engine: Engine,
) -> None:
    document = docx_of_size(MAX_RESUME_DOCUMENT_BYTES, ["Pessoa Ficticia"])
    compact = json.dumps(_body(DOCX_MEDIA_TYPE, document)).encode()
    # Whitespace before the closing brace fills the body to the exact limit.
    at_limit = compact[:-1] + b" " * (MAX_RESUME_TEXT_REQUEST_BYTES - len(compact)) + b"}"
    over = compact[:-1] + b" " * (MAX_RESUME_TEXT_REQUEST_BYTES + 1 - len(compact)) + b"}"
    headers = {**_auth(), "Content-Type": "application/json"}
    with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
        accepted = client.post(_PATH, headers=headers, content=at_limit)
        declared = client.post(_PATH, headers=headers, content=over)
        chunked = client.post(_PATH, headers=headers, content=_chunks(over))

    assert len(at_limit) == MAX_RESUME_TEXT_REQUEST_BYTES
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["text"] == "Pessoa Ficticia"
    assert declared.status_code == 413
    assert chunked.status_code == 413


def test_busy_extraction_is_refused_at_once_and_the_api_stays_responsive(
    postgresql_engine: Engine,
) -> None:
    slots = resume_document._slots
    assert slots.acquire(blocking=False)
    assert slots.acquire(blocking=False)
    try:
        with TestClient(create_app(_local_settings(), engine=postgresql_engine)) as client:
            started = time.monotonic()
            busy = client.post(
                _PATH, headers=_auth(), json=_body(PDF_MEDIA_TYPE, pdf([["Pessoa Ficticia"]]))
            )
            elapsed = time.monotonic() - started
            health = client.get("/api/health")
    finally:
        slots.release()
        slots.release()

    assert busy.status_code == 503
    assert busy.headers["Retry-After"] == "5"
    assert elapsed < 1
    assert health.status_code == 200


def test_oidc_extraction_requires_origin_and_csrf(postgresql_engine: Engine) -> None:
    authenticated_at = datetime.now(UTC) - timedelta(minutes=1)
    issued = IdentityService(SqlAlchemyIdentityUnitOfWorkFactory(postgresql_engine)).sign_in(
        SignInExternalIdentityCommand(
            issuer="https://identity.example.test",
            subject="resume-text-fictitious-subject",
            account_display_name="Pessoa OIDC Ficticia",
            authenticated_at=authenticated_at,
            session_expires_at=authenticated_at + timedelta(hours=8),
            allow_registration=True,
        )
    )
    csrf = issued.raw_csrf_token.get_secret_value()
    body = _body(PDF_MEDIA_TYPE, pdf([["Pessoa Ficticia"]]))
    with TestClient(
        create_app(_oidc_settings(), engine=postgresql_engine), base_url=_ORIGIN
    ) as client:
        client.cookies.set(SESSION_COOKIE_NAME, issued.raw_session_token.get_secret_value())
        client.cookies.set(CSRF_COOKIE_NAME, csrf)
        no_origin = client.post(_PATH, headers={"X-CSRF-Token": csrf}, json=body)
        no_csrf = client.post(_PATH, headers={"Origin": _ORIGIN}, json=body)
        accepted = client.post(_PATH, headers={"Origin": _ORIGIN, "X-CSRF-Token": csrf}, json=body)

    assert no_origin.status_code == 403
    assert no_csrf.status_code == 403
    assert accepted.status_code == 200, accepted.text
