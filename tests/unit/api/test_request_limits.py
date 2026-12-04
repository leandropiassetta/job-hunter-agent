"""Request body limits enforced at the ASGI boundary before parsing."""

from collections.abc import Iterator

from fastapi import Body, FastAPI
from fastapi.testclient import TestClient

from job_hunter.api.request_limits import RequestBodyLimitMiddleware

_LIMIT = 1024


def _application() -> tuple[FastAPI, list[int]]:
    reached: list[int] = []
    application = FastAPI()
    application.add_middleware(RequestBodyLimitMiddleware, max_body_bytes=_LIMIT)

    @application.post("/toml")
    def toml_endpoint(document: bytes = Body(media_type="application/toml")) -> dict[str, int]:
        reached.append(len(document))
        return {"size": len(document)}

    @application.post("/json")
    def json_endpoint(payload: dict[str, str]) -> dict[str, int]:
        reached.append(len(payload["value"]))
        return {"size": len(payload["value"])}

    return application, reached


def _json_body(total_size: int) -> bytes:
    envelope = b'{"value":""}'
    return b'{"value":"' + b"x" * (total_size - len(envelope)) + b'"}'


def _chunks(content: bytes, size: int = 100) -> Iterator[bytes]:
    for start in range(0, len(content), size):
        yield content[start : start + size]


def test_body_at_the_limit_reaches_the_parser_for_toml_and_json() -> None:
    application, reached = _application()
    with TestClient(application) as client:
        toml = client.post(
            "/toml",
            content=b"a" * _LIMIT,
            headers={"Content-Type": "application/toml"},
        )
        json_response = client.post(
            "/json",
            content=_json_body(_LIMIT),
            headers={"Content-Type": "application/json"},
        )
        chunked = client.post(
            "/toml",
            content=_chunks(b"a" * _LIMIT),
            headers={"Content-Type": "application/toml"},
        )

    assert toml.status_code == 200, toml.text
    assert json_response.status_code == 200, json_response.text
    assert chunked.status_code == 200, chunked.text
    assert len(reached) == 3


def test_declared_length_above_the_limit_is_rejected_before_the_handler() -> None:
    application, reached = _application()
    with TestClient(application) as client:
        toml = client.post(
            "/toml",
            content=b"a" * (_LIMIT + 1),
            headers={"Content-Type": "application/toml"},
        )
        json_response = client.post(
            "/json",
            content=_json_body(_LIMIT + 1),
            headers={"Content-Type": "application/json"},
        )

    assert toml.status_code == 413
    assert json_response.status_code == 413
    assert toml.json() == {"detail": "request body exceeds the size limit"}
    assert reached == []


def test_chunked_body_above_the_limit_is_rejected_before_the_handler() -> None:
    application, reached = _application()
    with TestClient(application) as client:
        toml = client.post(
            "/toml",
            content=_chunks(b"a" * (_LIMIT + 1)),
            headers={"Content-Type": "application/toml"},
        )
        json_response = client.post(
            "/json",
            content=_chunks(_json_body(_LIMIT + 1)),
            headers={"Content-Type": "application/json"},
        )

    assert toml.status_code == 413
    assert json_response.status_code == 413
    assert reached == []


def test_invalid_declared_length_is_rejected() -> None:
    application, reached = _application()
    with TestClient(application) as client:
        response = client.post(
            "/toml",
            content=b"a",
            headers={"Content-Type": "application/toml", "Content-Length": "not-a-number"},
        )

    assert response.status_code == 400
    assert reached == []


def test_a_path_limit_applies_only_to_its_exact_path() -> None:
    larger = 4 * _LIMIT
    reached: list[int] = []
    application = FastAPI()
    application.add_middleware(
        RequestBodyLimitMiddleware, max_body_bytes=_LIMIT, path_limits={"/large": larger}
    )

    @application.post("/large")
    def large_endpoint(payload: dict[str, str]) -> dict[str, int]:
        reached.append(len(payload["value"]))
        return {"size": len(payload["value"])}

    @application.post("/json")
    def json_endpoint(payload: dict[str, str]) -> dict[str, int]:
        reached.append(len(payload["value"]))
        return {"size": len(payload["value"])}

    headers = {"Content-Type": "application/json"}
    with TestClient(application) as client:
        at_limit = client.post("/large", headers=headers, content=_json_body(larger))
        declared = client.post("/large", headers=headers, content=_json_body(larger + 1))
        chunked = client.post("/large", headers=headers, content=_chunks(_json_body(larger + 1)))
        other = client.post("/json", headers=headers, content=_json_body(_LIMIT + 1))
        prefix = client.post("/large/x", headers=headers, content=_json_body(_LIMIT + 1))

    assert at_limit.status_code == 200
    assert declared.status_code == 413
    assert chunked.status_code == 413
    assert other.status_code == 413
    assert prefix.status_code == 413
    assert reached == [larger - len(b'{"value":""}')]
