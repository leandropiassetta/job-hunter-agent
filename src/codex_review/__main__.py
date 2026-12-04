"""CLI: ``python -m codex_review init`` and ``python -m codex_review review``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from codex_review.git_context import ContextRefused, repository_root, require_commit
from codex_review.policy import (
    ExecutionPolicy,
    LedgerRefused,
    MissionHeader,
    ensure_ledger_location,
    init_ledger,
)
from codex_review.runner import ReviewRequest, run_review

EXIT_CODES = {
    "ACCEPTED": 0,
    "INITIALIZED": 0,
    "RESPONSE_REJECTED": 1,
    "TIMEOUT": 3,
    "PROCESS_FAILED": 4,
    "LEDGER_REFUSED": 5,
    "CONTEXT_REFUSED": 5,
    "SANDBOX_REFUSED": 5,
    "REQUEST_REFUSED": 5,
    "WORKTREE_CHANGED": 6,
    "CLONE_CHANGED": 6,
}


def _add_policy_arguments(parser: argparse.ArgumentParser) -> None:
    defaults = ExecutionPolicy()
    parser.add_argument("--max-calls", type=int, default=defaults.max_calls)
    parser.add_argument("--max-correction-rounds", type=int, default=defaults.max_correction_rounds)
    parser.add_argument("--timeout", type=int, default=defaults.timeout_s)
    parser.add_argument("--kill-grace", type=int, default=defaults.kill_grace_s)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m codex_review")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="create the mission ledger")
    init.add_argument("--repo", type=Path, default=Path.cwd())
    init.add_argument("--ledger", type=Path, required=True)
    init.add_argument("--mission", required=True)
    init.add_argument("--work-record", required=True)
    init.add_argument("--base", required=True)
    init.add_argument("--authorization", required=True)
    init.add_argument("--prior-calls", type=int, default=0)
    _add_policy_arguments(init)

    review = commands.add_parser("review", help="run one gated Codex review")
    review.add_argument("--repo", type=Path, default=Path.cwd())
    review.add_argument("--ledger", type=Path, required=True)
    review.add_argument("--mission", required=True)
    review.add_argument("--base", required=True)
    review.add_argument("--candidate", required=True)
    review.add_argument("--handoff", required=True)
    review.add_argument("--codex-bin", default="codex")
    review.add_argument("--model")
    review.add_argument("--reasoning-effort")
    review.add_argument("--focus")
    _add_policy_arguments(review)
    return parser


def _policy(arguments: argparse.Namespace) -> ExecutionPolicy:
    return ExecutionPolicy(
        max_calls=arguments.max_calls,
        max_correction_rounds=arguments.max_correction_rounds,
        timeout_s=arguments.timeout,
        kill_grace_s=arguments.kill_grace,
    )


def _init(arguments: argparse.Namespace) -> dict[str, Any]:
    repo = repository_root(arguments.repo)
    ensure_ledger_location(arguments.ledger, repo)
    require_commit(repo, "base_sha", arguments.base)
    header = MissionHeader(
        mission_id=arguments.mission,
        work_record=arguments.work_record,
        repository=str(repo),
        base_sha=arguments.base,
        authorization=arguments.authorization,
        prior_calls=arguments.prior_calls,
        policy=_policy(arguments),
        created_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    init_ledger(arguments.ledger, header)
    return {"status": "INITIALIZED", "ledger": str(arguments.ledger), "header": header.to_json()}


def _review(arguments: argparse.Namespace) -> dict[str, Any]:
    request = ReviewRequest(
        repo=arguments.repo,
        ledger_path=arguments.ledger,
        mission_id=arguments.mission,
        base_sha=arguments.base,
        candidate_sha=arguments.candidate,
        handoff=arguments.handoff,
        policy=_policy(arguments),
        codex_bin=arguments.codex_bin,
        model=arguments.model,
        reasoning_effort=arguments.reasoning_effort,
        focus=arguments.focus,
    )
    return run_review(request).to_json()


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        result = _init(arguments) if arguments.command == "init" else _review(arguments)
    except LedgerRefused as exc:
        result = {"status": "LEDGER_REFUSED", "errors": [str(exc)]}
    except ContextRefused as exc:
        result = {"status": "CONTEXT_REFUSED", "errors": [str(exc)]}
    except ValueError as exc:
        result = {"status": "REQUEST_REFUSED", "errors": [str(exc)]}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return EXIT_CODES[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
