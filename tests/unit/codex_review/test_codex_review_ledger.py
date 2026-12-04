"""Mission ledger: canonical header, atomic reservations and call limits."""

import json
import os
from pathlib import Path
from typing import Any

import pytest

from codex_review.policy import (
    ExecutionPolicy,
    LedgerRefused,
    MissionHeader,
    ResultRecord,
    ensure_ledger_location,
    init_ledger,
    open_ledger,
)

BASE = "a1" * 20
REPOSITORY = "/ficticio/repositorio"
NOW = "2026-11-30T10:00:00Z"


def _header(**overrides: Any) -> MissionHeader:
    values: dict[str, Any] = {
        "mission_id": "missao-ficticia",
        "work_record": "docs/work/2026-11-30-ficticio.md",
        "repository": REPOSITORY,
        "base_sha": BASE,
        "authorization": "Autorizacao ficticia do Product Owner.",
        "prior_calls": 0,
        "policy": ExecutionPolicy(),
        "created_at": NOW,
    }
    values.update(overrides)
    return MissionHeader(**values)


def _candidate(number: int) -> str:
    return f"{number:040x}"


def _ledger(tmp_path: Path, **overrides: Any) -> Path:
    path = tmp_path / "ledger.jsonl"
    init_ledger(path, _header(**overrides))
    return path


def _call(
    path: Path,
    candidate: str,
    *,
    status: str = "ACCEPTED",
    verdict: str | None = "APPROVED",
    policy: ExecutionPolicy | None = None,
) -> int:
    with open_ledger(path) as ledger:
        ledger.ensure_can_call(
            mission_id="missao-ficticia",
            policy=policy or ExecutionPolicy(),
            repository=REPOSITORY,
            candidate_sha=candidate,
        )
        call = ledger.reserve(base_sha=BASE, candidate_sha=candidate, started_at=NOW)
        ledger.record_result(
            ResultRecord(
                call=call,
                status=status,
                verdict=verdict,
                exit_code=0,
                duration_s=1.5,
                tokens=10,
                run_dir="/tmp/ficticio",
                finished_at=NOW,
            )
        )
    return call


def _ensure(path: Path, candidate: str, **overrides: Any) -> None:
    arguments: dict[str, Any] = {
        "mission_id": "missao-ficticia",
        "policy": ExecutionPolicy(),
        "repository": REPOSITORY,
        "candidate_sha": candidate,
    }
    arguments.update(overrides)
    with open_ledger(path) as ledger:
        ledger.ensure_can_call(**arguments)


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_init_writes_the_canonical_header(tmp_path: Path) -> None:
    path = _ledger(tmp_path, prior_calls=3, policy=ExecutionPolicy(max_calls=6))

    assert _lines(path) == [
        {
            "type": "mission",
            "ledger_version": 1,
            "mission_id": "missao-ficticia",
            "work_record": "docs/work/2026-11-30-ficticio.md",
            "repository": REPOSITORY,
            "base_sha": BASE,
            "authorization": "Autorizacao ficticia do Product Owner.",
            "prior_calls": 3,
            "policy": {
                "policy_version": 1,
                "max_calls": 6,
                "max_correction_rounds": 2,
                "timeout_s": 180,
                "kill_grace_s": 5,
            },
            "created_at": NOW,
        }
    ]
    assert path.stat().st_mode & 0o777 == 0o600


def test_init_refuses_an_existing_ledger(tmp_path: Path) -> None:
    path = _ledger(tmp_path)
    before = path.read_bytes()

    with pytest.raises(LedgerRefused, match="already exists"):
        init_ledger(path, _header())

    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "overrides",
    [
        {"mission_id": "Missao"},
        {"mission_id": ""},
        {"mission_id": "a" * 65},
        {"work_record": "/docs/work/x.md"},
        {"work_record": "docs/work/../x.md"},
        {"work_record": "docs/other/x.md"},
        {"work_record": "docs/work/x.txt"},
        {"repository": "relativo"},
        {"base_sha": BASE[:7]},
        {"authorization": "   "},
        {"authorization": "x" * 2001},
        {"prior_calls": -1},
        {"prior_calls": 5},
        {"prior_calls": True},
        {"created_at": "2026-11-30 10:00:00"},
    ],
)
def test_init_refuses_invalid_header_fields(tmp_path: Path, overrides: dict[str, Any]) -> None:
    with pytest.raises(LedgerRefused):
        init_ledger(tmp_path / "ledger.jsonl", _header(**overrides))

    assert not (tmp_path / "ledger.jsonl").exists()


@pytest.mark.parametrize(
    "overrides",
    [
        {"max_calls": 0},
        {"max_calls": 21},
        {"max_calls": True},
        {"max_calls": 4.0},
        {"max_calls": "4"},
        {"max_correction_rounds": -1},
        {"max_correction_rounds": 6},
        {"timeout_s": 29},
        {"timeout_s": 3601},
        {"kill_grace_s": 0},
        {"kill_grace_s": 61},
    ],
)
def test_policy_rejects_values_outside_the_normative_table(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        ExecutionPolicy(**overrides)


def _rewrite_header(path: Path, mutate: Any) -> None:
    lines = path.read_text().splitlines()
    header = json.loads(lines[0])
    mutate(header)
    lines[0] = json.dumps(header)
    path.write_text("\n".join(lines) + "\n")


@pytest.mark.parametrize(
    "mutation",
    [
        lambda h: h.pop("authorization"),
        lambda h: h.update(extra=1),
        lambda h: h["policy"].update(extra=1),
        lambda h: h["policy"].pop("timeout_s"),
        lambda h: h.update(prior_calls=False),
        lambda h: h.update(prior_calls="0"),
        lambda h: h.update(prior_calls=0.5),
        lambda h: h["policy"].update(max_calls=0),
        lambda h: h["policy"].update(policy_version=2),
        lambda h: h.update(ledger_version=2),
        lambda h: h.update(type="other"),
    ],
    ids=[
        "missing-key",
        "extra-key",
        "extra-policy-key",
        "missing-policy-key",
        "boolean",
        "numeric-string",
        "fraction",
        "max-calls-zero",
        "policy-version",
        "ledger-version",
        "type",
    ],
)
def test_open_refuses_a_non_canonical_header(tmp_path: Path, mutation: Any) -> None:
    path = _ledger(tmp_path)
    _rewrite_header(path, mutation)

    with pytest.raises(LedgerRefused), open_ledger(path):
        pass


def test_open_refuses_a_missing_ledger(tmp_path: Path) -> None:
    with pytest.raises(LedgerRefused, match="does not exist"), open_ledger(tmp_path / "x.jsonl"):
        pass


@pytest.mark.parametrize(
    "suffix",
    [
        '{"type": "reservation", "call": 1',
        '{"type": "reservation", "call": 1}\n',
        '{"type": "unknown"}\n',
        "not json\n",
        json.dumps(
            {
                "type": "result",
                "call": 1,
                "status": "ACCEPTED",
                "verdict": None,
                "exit_code": 0,
                "duration_s": 1,
                "tokens": None,
                "run_dir": "/tmp/x",
                "finished_at": NOW,
            }
        )
        + "\n",
        json.dumps(
            {
                "type": "reservation",
                "call": 2,
                "base_sha": BASE,
                "candidate_sha": _candidate(1),
                "started_at": NOW,
            }
        )
        + "\n",
    ],
    ids=[
        "truncated",
        "incomplete-reservation",
        "unknown-type",
        "not-json",
        "result-without-reservation",
        "out-of-sequence-call",
    ],
)
def test_open_refuses_malformed_ledgers(tmp_path: Path, suffix: str) -> None:
    path = _ledger(tmp_path)
    with path.open("a") as handle:
        handle.write(suffix)

    with pytest.raises(LedgerRefused), open_ledger(path):
        pass


def test_concurrent_invocation_is_refused(tmp_path: Path) -> None:
    path = _ledger(tmp_path)

    with open_ledger(path), pytest.raises(LedgerRefused, match="locked"), open_ledger(path):
        pass


def test_default_limit_accepts_the_fourth_call_and_refuses_the_fifth(tmp_path: Path) -> None:
    path = _ledger(tmp_path)

    assert [_call(path, _candidate(n)) for n in range(1, 5)] == [1, 2, 3, 4]
    with pytest.raises(LedgerRefused, match="call limit"):
        _ensure(path, _candidate(5))


def test_prior_calls_count_towards_the_mission_limit(tmp_path: Path) -> None:
    policy = ExecutionPolicy(max_calls=6)
    path = _ledger(tmp_path, prior_calls=3, policy=policy)

    calls = [_call(path, _candidate(n), policy=policy) for n in range(1, 4)]

    assert calls == [4, 5, 6]
    with pytest.raises(LedgerRefused, match="call limit"):
        _ensure(path, _candidate(4), policy=policy)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"mission_id": "outra-missao"}, "mission"),
        ({"policy": ExecutionPolicy(timeout_s=600)}, "policy"),
        ({"repository": "/outro/repositorio"}, "repository"),
    ],
)
def test_divergent_identity_or_policy_is_refused(
    tmp_path: Path, overrides: dict[str, Any], message: str
) -> None:
    path = _ledger(tmp_path)

    with pytest.raises(LedgerRefused, match=message):
        _ensure(path, _candidate(1), **overrides)


def test_reservation_is_durable_and_blocks_when_the_result_is_missing(tmp_path: Path) -> None:
    path = _ledger(tmp_path)
    with open_ledger(path) as ledger:
        ledger.reserve(base_sha=BASE, candidate_sha=_candidate(1), started_at=NOW)

    assert _lines(path)[-1]["type"] == "reservation"
    with pytest.raises(LedgerRefused, match="without a result"):
        _ensure(path, _candidate(2))


@pytest.mark.parametrize(
    "status", ["TIMEOUT", "PROCESS_FAILED", "RESPONSE_REJECTED", "WORKTREE_CHANGED"]
)
def test_a_non_accepted_result_blocks_new_calls(tmp_path: Path, status: str) -> None:
    path = _ledger(tmp_path)
    _call(path, _candidate(1), status=status, verdict=None)

    with pytest.raises(LedgerRefused, match="not accepted"):
        _ensure(path, _candidate(2))


def test_correction_rounds_are_limited(tmp_path: Path) -> None:
    policy = ExecutionPolicy(max_calls=6)
    path = _ledger(tmp_path, policy=policy)
    for number in range(1, 4):
        _call(path, _candidate(number), verdict="CHANGES_REQUESTED", policy=policy)

    with pytest.raises(LedgerRefused, match="correction rounds"):
        _ensure(path, _candidate(4), policy=policy)


def test_the_same_candidate_cannot_be_reviewed_again_after_changes_requested(
    tmp_path: Path,
) -> None:
    path = _ledger(tmp_path)
    _call(path, _candidate(1), verdict="CHANGES_REQUESTED")

    with pytest.raises(LedgerRefused, match="same candidate"):
        _ensure(path, _candidate(1))
    _ensure(path, _candidate(2))


def test_record_result_requires_the_open_reservation(tmp_path: Path) -> None:
    path = _ledger(tmp_path)
    with open_ledger(path) as ledger, pytest.raises(LedgerRefused, match="reservation"):
        ledger.record_result(
            ResultRecord(
                call=1,
                status="ACCEPTED",
                verdict="APPROVED",
                exit_code=0,
                duration_s=1.0,
                tokens=None,
                run_dir="/tmp/x",
                finished_at=NOW,
            )
        )


def _valid_result_document() -> dict[str, Any]:
    return {
        "type": "result",
        "call": 1,
        "status": "ACCEPTED",
        "verdict": "APPROVED",
        "exit_code": 0,
        "duration_s": 1.0,
        "tokens": 1,
        "run_dir": "/tmp/x",
        "finished_at": NOW,
    }


@pytest.mark.parametrize(
    "field",
    ["status", "verdict", "exit_code", "duration_s", "tokens", "run_dir", "finished_at", "call"],
)
@pytest.mark.parametrize("value", [["ACCEPTED"], {"x": 1}], ids=["list", "object"])
def test_open_refuses_non_scalar_result_fields(tmp_path: Path, field: str, value: Any) -> None:
    path = _ledger(tmp_path)
    reservation = {
        "type": "reservation",
        "call": 1,
        "base_sha": BASE,
        "candidate_sha": _candidate(1),
        "started_at": NOW,
    }
    result = {**_valid_result_document(), field: value}
    with path.open("a") as handle:
        handle.write(json.dumps(reservation) + "\n" + json.dumps(result) + "\n")

    with pytest.raises(LedgerRefused), open_ledger(path):
        pass


@pytest.mark.parametrize(
    "mutation",
    [
        lambda h: h.update(type=["mission"]),
        lambda h: h.update(mission_id=["missao"]),
        lambda h: h.update(work_record={"x": 1}),
        lambda h: h.update(policy=[1]),
        lambda h: h["policy"].update(max_calls=[4]),
    ],
    ids=["type", "mission-id", "work-record", "policy", "max-calls"],
)
def test_open_refuses_non_scalar_header_fields(tmp_path: Path, mutation: Any) -> None:
    path = _ledger(tmp_path)
    _rewrite_header(path, mutation)

    with pytest.raises(LedgerRefused), open_ledger(path):
        pass


def test_short_writes_are_completed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _ledger(tmp_path)
    real_write = os.write

    def short_write(descriptor: int, data: bytes) -> int:
        return real_write(descriptor, data[: max(1, len(data) // 3)])

    monkeypatch.setattr(os, "write", short_write)
    with open_ledger(path) as ledger:
        ledger.reserve(base_sha=BASE, candidate_sha=_candidate(1), started_at=NOW)
    monkeypatch.undo()

    assert _lines(path)[-1]["candidate_sha"] == _candidate(1)
    with pytest.raises(LedgerRefused, match="without a result"):
        _ensure(path, _candidate(2))


def test_a_failed_write_refuses_the_reservation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _ledger(tmp_path)
    monkeypatch.setattr(os, "write", lambda descriptor, data: 0)

    with open_ledger(path) as ledger:
        with pytest.raises(LedgerRefused, match="write"):
            ledger.reserve(base_sha=BASE, candidate_sha=_candidate(1), started_at=NOW)
        assert ledger.reservations == []


@pytest.mark.parametrize(
    "location",
    ["inside", "relative-inside", "symlink-into-repo", "symlink-inside-repo"],
)
def test_ledger_location_inside_the_repository_is_refused(tmp_path: Path, location: str) -> None:
    repository = tmp_path / "repo"
    (repository / "config" / "local").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    candidates = {
        "inside": repository / "config" / "local" / "ledger.jsonl",
        "relative-inside": Path(os.path.relpath(repository / "ledger.jsonl")),
        "symlink-into-repo": outside / "link.jsonl",
        "symlink-inside-repo": repository / "config" / "local" / "link.jsonl",
    }
    if location == "symlink-into-repo":
        candidates[location].symlink_to(repository / "config" / "local" / "real.jsonl")
    if location == "symlink-inside-repo":
        candidates[location].symlink_to(outside / "real.jsonl")

    with pytest.raises(LedgerRefused, match="outside the repository"):
        ensure_ledger_location(candidates[location], repository)


def test_ledger_location_outside_the_repository_is_accepted(tmp_path: Path) -> None:
    repository = tmp_path / "repo"
    repository.mkdir()

    ensure_ledger_location(tmp_path / "outside" / "ledger.jsonl", repository)


@pytest.mark.parametrize(
    "raw_duration",
    ["true", "-1", "-0.5", str(10**400), "1e400", "86400.5", '"1.0"', "NaN", "Infinity"],
    ids=[
        "boolean",
        "negative-int",
        "negative-float",
        "giant-int",
        "overflow-float",
        "above-domain",
        "string",
        "nan",
        "infinity",
    ],
)
def test_open_refuses_duration_outside_its_domain(tmp_path: Path, raw_duration: str) -> None:
    path = _ledger(tmp_path)
    reservation = {
        "type": "reservation",
        "call": 1,
        "base_sha": BASE,
        "candidate_sha": _candidate(1),
        "started_at": NOW,
    }
    result = json.dumps({**_valid_result_document(), "duration_s": "__DURATION__"})
    result = result.replace('"__DURATION__"', raw_duration)
    with path.open("a") as handle:
        handle.write(json.dumps(reservation) + "\n" + result + "\n")

    with pytest.raises(LedgerRefused), open_ledger(path):
        pass


@pytest.mark.parametrize("duration", [0, 1.5, 86400])
def test_open_accepts_duration_inside_its_domain(tmp_path: Path, duration: float) -> None:
    path = _ledger(tmp_path)
    _call(path, _candidate(1))
    lines = path.read_text().splitlines()
    result = json.loads(lines[-1])
    result["duration_s"] = duration
    lines[-1] = json.dumps(result)
    path.write_text("\n".join(lines) + "\n")

    with open_ledger(path) as ledger:
        assert ledger.results[-1].duration_s == duration
