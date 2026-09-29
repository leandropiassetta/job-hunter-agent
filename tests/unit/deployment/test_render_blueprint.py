"""Contract tests for the private Render deployment Blueprint."""

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
BLUEPRINT_PATH = ROOT / "deploy" / "render" / "blueprint.example.yaml"
RENDER_BLUEPRINT_PATH = ROOT / "render.yaml"
IMAGE_DIGEST_MARKER = "sha256:REPLACE_WITH_RELEASE_DIGEST"
RELEASE_IMAGE = (
    "ghcr.io/leandropiassetta/job-hunter-agent"
    "@sha256:e7e4045e322d02a03a969fd8ab8da31c07c2c9148672e909083c69120a75a38e"
)
RELEASE_WORKFLOW_PATH = ROOT / ".github" / "workflows" / "release-image.yml"
QUALITY_WORKFLOW_PATH = ROOT / ".github" / "workflows" / "quality.yml"


def _blueprint(path: Path = BLUEPRINT_PATH) -> dict[str, Any]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)
    return raw


def _environment(service: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["key"]: entry for entry in service["envVars"]}


def test_render_blueprint_keeps_release_and_database_contracts() -> None:
    blueprint = _blueprint()
    service = blueprint["services"][0]
    database = blueprint["databases"][0]
    environment = _environment(service)

    assert service["runtime"] == "image"
    assert service["image"]["url"].endswith(IMAGE_DIGEST_MARKER)
    assert ":latest" not in service["image"]["url"]
    assert service["plan"] != "free"
    assert service["preDeployCommand"] == "alembic upgrade head"
    assert service["healthCheckPath"] == "/api/ready"
    assert service["dockerCommand"] == "/app/deploy/render/start-web"
    assert database["plan"] != "free"
    assert database["postgresMajorVersion"] == "17"
    assert database["ipAllowList"] == []
    assert environment["JOB_HUNTER_DATABASE_URL"]["fromDatabase"] == {
        "name": database["name"],
        "property": "connectionString",
    }


def test_render_blueprint_keeps_oidc_closed_and_secrets_out_of_git() -> None:
    service = _blueprint()["services"][0]
    environment = _environment(service)

    assert environment["JOB_HUNTER_AUTH_MODE"]["value"] == "oidc"
    assert environment["JOB_HUNTER_OIDC_ALLOW_REGISTRATION"]["value"] == "false"
    assert environment["JOB_HUNTER_OIDC_CLIENT_ID"] == {
        "key": "JOB_HUNTER_OIDC_CLIENT_ID",
        "sync": False,
    }
    assert environment["JOB_HUNTER_OIDC_CLIENT_SECRET"] == {
        "key": "JOB_HUNTER_OIDC_CLIENT_SECRET",
        "sync": False,
    }
    assert environment["JOB_HUNTER_OIDC_TRANSACTION_KEY"]["generateValue"] is True


def test_effective_blueprint_pins_reviewed_release_without_configuration_drift() -> None:
    template = _blueprint()
    effective = _blueprint(RENDER_BLUEPRINT_PATH)
    effective_text = RENDER_BLUEPRINT_PATH.read_text(encoding="utf-8")

    assert effective["services"][0]["image"]["url"] == RELEASE_IMAGE
    template["services"][0]["image"]["url"] = RELEASE_IMAGE
    assert effective == template
    assert IMAGE_DIGEST_MARKER not in effective_text
    assert "Release: private-v0.1.0-rc.3" in effective_text
    assert "Source: 9dce699cf7e748a8a1f86a2665cb29b20232102f" in effective_text


def test_release_workflow_requires_deliberate_tag_and_emits_supply_chain_metadata() -> None:
    workflow = RELEASE_WORKFLOW_PATH.read_text(encoding="utf-8")

    assert '      - "private-v*"' in workflow
    assert "workflow_dispatch:" not in workflow
    assert "platforms: linux/amd64" in workflow
    assert "provenance: mode=max" in workflow
    assert "sbom: true" in workflow
    assert "steps.publish.outputs.digest" in workflow
    assert "uses: ./.github/workflows/quality.yml" in workflow
    assert "needs: quality" in workflow
    assert "docker/setup-buildx-action@f87e5991a6d7451dcb8d9637bfbc97413f497069" in workflow
    assert 'git show -s --format=%cI "$GITHUB_SHA"' in workflow
    assert "BUILD_DATE=${{ steps.build-metadata.outputs.created }}" in workflow
    assert "github.event.repository.updated_at" not in workflow
    assert 'docker pull "$IMAGE_NAME@$DIGEST"' in workflow
    assert "id-token: write" not in workflow
    assert "attestations: write" not in workflow
    assert "uses: actions/checkout@v" not in workflow
    assert "uses: docker/setup-buildx-action@v" not in workflow
    assert "uses: docker/login-action@v" not in workflow
    assert "uses: docker/build-push-action@v" not in workflow


def test_quality_workflow_runs_for_branches_without_competing_for_release_tags() -> None:
    workflow = QUALITY_WORKFLOW_PATH.read_text(encoding="utf-8")

    assert '  push:\n    branches:\n      - "**"' in workflow
    assert "tags-ignore:" not in workflow
    assert "  workflow_call:" in workflow
