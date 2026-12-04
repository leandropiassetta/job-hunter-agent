"""The versioned OpenAPI document is current, faithful and exported offline."""

import os
import subprocess
import sys
import types
import typing
from enum import Enum
from pathlib import Path
from typing import Any

import pytest
from fastapi.routing import APIRoute
from pydantic import BaseModel

from job_hunter.api.app import create_app
from job_hunter.api.openapi_export import (
    DatabaseAccessForbiddenError,
    build_openapi_document,
    export_settings,
    forbidden_engine,
    render_openapi,
)
from job_hunter.api.settings import AuthenticationMode

_COMMITTED = Path("frontend/openapi.json")


def test_committed_openapi_matches_the_backend() -> None:
    assert _COMMITTED.read_text(encoding="ascii") == render_openapi(), (
        "frontend/openapi.json is stale: run `job-hunter export-openapi` and "
        "`npm run generate` in frontend/"
    )


def test_export_engine_refuses_every_connection() -> None:
    with pytest.raises(DatabaseAccessForbiddenError):
        forbidden_engine().connect()


def test_export_runs_offline_and_is_deterministic(tmp_path: Path) -> None:
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("JOB_HUNTER_")
    }
    outputs = []
    for attempt in range(2):
        target = tmp_path / f"openapi-{attempt}.json"
        subprocess.run(
            [sys.executable, "-m", "job_hunter", "export-openapi", "--output", str(target)],
            check=True,
            env=environment,
            capture_output=True,
        )
        outputs.append(target.read_bytes())
    assert outputs[0] == outputs[1] == _COMMITTED.read_bytes()


def _refs(schema: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(schema, dict):
        reference = schema.get("$ref")
        if isinstance(reference, str):
            found.add(reference.rsplit("/", maxsplit=1)[-1])
        for value in schema.values():
            found |= _refs(value)
    elif isinstance(schema, list):
        for value in schema:
            found |= _refs(value)
    return found


def _nested_types(annotation: Any) -> set[type]:
    if isinstance(annotation, type) and issubclass(annotation, (BaseModel, Enum)):
        return {annotation}
    found: set[type] = set()
    for argument in typing.get_args(annotation):
        found |= _nested_types(argument)
    if isinstance(annotation, types.UnionType):
        for argument in annotation.__args__:
            found |= _nested_types(argument)
    return found


def _assert_model_matches(
    model: type[BaseModel],
    name: str,
    schemas: dict[str, Any],
    checked: set[str],
) -> None:
    if name in checked:
        return
    checked.add(name)
    schema = schemas[name]
    fields = {
        field.serialization_alias or field.alias or key: field
        for key, field in model.model_fields.items()
    }
    assert set(schema["properties"]) == set(fields), name
    assert set(schema.get("required", ())) == set(fields), f"{name}: every field is required"
    assert schema.get("additionalProperties") is False, name
    for field_name, field in fields.items():
        property_refs = _refs(schema["properties"][field_name])
        for nested in _nested_types(field.annotation):
            if issubclass(nested, Enum):
                assert nested.__name__ in property_refs, f"{name}.{field_name}"
                assert schemas[nested.__name__]["enum"] == [member.value for member in nested]
            elif issubclass(nested, BaseModel):
                candidates = {nested.__name__, f"{nested.__name__}-Output"} & property_refs
                assert len(candidates) == 1, f"{name}.{field_name} -> {nested.__name__}"
                _assert_model_matches(nested, candidates.pop(), schemas, checked)


def test_every_response_schema_is_faithful_to_its_pydantic_model() -> None:
    document = build_openapi_document()
    schemas = document["components"]["schemas"]
    application = create_app(export_settings(), engine=forbidden_engine())
    checked: set[str] = set()
    routes = [
        route
        for route in application.routes
        if isinstance(route, APIRoute) and route.include_in_schema and route.response_model
    ]
    assert routes
    for route in routes:
        model = route.response_model
        assert isinstance(model, type) and issubclass(model, BaseModel), route.name
        status = str(route.status_code or 200)
        (method,) = tuple(route.methods or ())
        operation = document["paths"][route.path_format][method.lower()]
        content = operation["responses"][status]["content"]["application/json"]["schema"]
        (name,) = _refs(content)
        _assert_model_matches(model, name, schemas, checked)
    assert {"OpportunityDetail", "DashboardProfileResponse", "ResumeContent-Output"} <= checked


def test_authentication_configuration_contract_is_closed() -> None:
    schemas = build_openapi_document()["components"]["schemas"]
    response = schemas["AuthenticationConfigurationResponse"]
    assert response["required"] == ["mode"]
    assert response["additionalProperties"] is False
    assert schemas["AuthenticationMode"]["enum"] == [mode.value for mode in AuthenticationMode]
