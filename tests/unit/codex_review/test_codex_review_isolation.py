"""The review tool stays decoupled from the Job Hunter product."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _imported_roots(package: Path) -> set[str]:
    roots: set[str] = set()
    for source in package.rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                roots.add(node.module.split(".")[0])
    return roots


def test_codex_review_does_not_import_job_hunter() -> None:
    assert "job_hunter" not in _imported_roots(ROOT / "src" / "codex_review")


def test_job_hunter_does_not_import_codex_review() -> None:
    assert "codex_review" not in _imported_roots(ROOT / "src" / "job_hunter")


def test_codex_review_is_outside_the_wheel_and_the_image() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert 'packages = ["src/job_hunter"]' in pyproject
    assert "src/codex_review" in dockerignore
