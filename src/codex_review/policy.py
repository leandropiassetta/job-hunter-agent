"""Execution policy and the append-only mission ledger of real Codex calls.

The ledger is created only by ``init_ledger`` and opened under an exclusive,
non-blocking ``flock`` held for the whole invocation. A reservation is made
durable before the Codex process starts, so an interrupted call still counts
and blocks further calls until a human starts a new authorized ledger.
"""

from __future__ import annotations

import fcntl
import json
import math
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from codex_review.contract import SHA_PATTERN, StrictJSONError, parse_strict_json

LEDGER_VERSION = 1
MAX_DURATION_S = 86400
POLICY_VERSION = 1
RESULT_STATUSES = frozenset(
    {
        "ACCEPTED",
        "RESPONSE_REJECTED",
        "TIMEOUT",
        "PROCESS_FAILED",
        "WORKTREE_CHANGED",
        "CLONE_CHANGED",
    }
)
VERDICTS = frozenset({"APPROVED", "CHANGES_REQUESTED", "BLOCKED"})
MISSION_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
TIMESTAMP_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_HEADER_KEYS = frozenset(
    {
        "type",
        "ledger_version",
        "mission_id",
        "work_record",
        "repository",
        "base_sha",
        "authorization",
        "prior_calls",
        "policy",
        "created_at",
    }
)
_POLICY_KEYS = frozenset(
    {"policy_version", "max_calls", "max_correction_rounds", "timeout_s", "kill_grace_s"}
)
_RESERVATION_KEYS = frozenset({"type", "call", "base_sha", "candidate_sha", "started_at"})
_RESULT_KEYS = frozenset(
    {
        "type",
        "call",
        "status",
        "verdict",
        "exit_code",
        "duration_s",
        "tokens",
        "run_dir",
        "finished_at",
    }
)


class LedgerRefused(Exception):
    """The ledger forbids a new call or is not trustworthy."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_duration(value: Any) -> bool:
    """A finite, non-negative number of seconds within one day, never a boolean."""
    if _is_int(value):
        return bool(0 <= value <= MAX_DURATION_S)
    return isinstance(value, float) and math.isfinite(value) and 0 <= value <= MAX_DURATION_S


def _require_int(name: str, value: Any, low: int, high: int) -> None:
    if not _is_int(value) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer between {low} and {high}, got {value!r}")


@dataclass(frozen=True)
class ExecutionPolicy:
    max_calls: int = 4
    max_correction_rounds: int = 2
    timeout_s: int = 180
    kill_grace_s: int = 5
    policy_version: int = field(default=POLICY_VERSION)

    def __post_init__(self) -> None:
        _require_int("policy_version", self.policy_version, POLICY_VERSION, POLICY_VERSION)
        _require_int("max_calls", self.max_calls, 1, 20)
        _require_int("max_correction_rounds", self.max_correction_rounds, 0, 5)
        _require_int("timeout_s", self.timeout_s, 30, 3600)
        _require_int("kill_grace_s", self.kill_grace_s, 1, 60)

    def to_json(self) -> dict[str, int]:
        return {
            "policy_version": self.policy_version,
            "max_calls": self.max_calls,
            "max_correction_rounds": self.max_correction_rounds,
            "timeout_s": self.timeout_s,
            "kill_grace_s": self.kill_grace_s,
        }


@dataclass(frozen=True)
class MissionHeader:
    mission_id: str
    work_record: str
    repository: str
    base_sha: str
    authorization: str
    prior_calls: int
    policy: ExecutionPolicy
    created_at: str

    def validate(self) -> None:
        if not isinstance(self.mission_id, str) or not MISSION_ID_PATTERN.match(self.mission_id):
            raise ValueError(f"invalid mission_id {self.mission_id!r}")
        record = PurePosixPath(self.work_record) if isinstance(self.work_record, str) else None
        if (
            record is None
            or record.is_absolute()
            or ".." in record.parts
            or record.parts[:2] != ("docs", "work")
            or len(record.parts) != 3
            or record.suffix != ".md"
        ):
            raise ValueError(f"invalid work_record {self.work_record!r}")
        if not isinstance(self.repository, str) or not os.path.isabs(self.repository):
            raise ValueError(f"repository must be an absolute path, got {self.repository!r}")
        if not isinstance(self.base_sha, str) or not SHA_PATTERN.match(self.base_sha):
            raise ValueError(f"invalid base_sha {self.base_sha!r}")
        if (
            not isinstance(self.authorization, str)
            or not 1 <= len(self.authorization) <= 2000
            or not self.authorization.strip()
        ):
            raise ValueError("authorization must be a non-empty text up to 2000 characters")
        if not isinstance(self.policy, ExecutionPolicy):
            raise ValueError("policy must be an ExecutionPolicy")
        _require_int("prior_calls", self.prior_calls, 0, self.policy.max_calls)
        if not isinstance(self.created_at, str) or not TIMESTAMP_PATTERN.match(self.created_at):
            raise ValueError(f"invalid created_at {self.created_at!r}")

    def to_json(self) -> dict[str, Any]:
        return {
            "type": "mission",
            "ledger_version": LEDGER_VERSION,
            "mission_id": self.mission_id,
            "work_record": self.work_record,
            "repository": self.repository,
            "base_sha": self.base_sha,
            "authorization": self.authorization,
            "prior_calls": self.prior_calls,
            "policy": self.policy.to_json(),
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class Reservation:
    call: int
    base_sha: str
    candidate_sha: str
    started_at: str


@dataclass(frozen=True)
class ResultRecord:
    call: int
    status: str
    verdict: str | None
    exit_code: int | None
    duration_s: float
    tokens: int | None
    run_dir: str
    finished_at: str


def _dump(document: dict[str, Any]) -> bytes:
    return (json.dumps(document, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def _write_all(descriptor: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(descriptor, view)
        if written <= 0:
            raise LedgerRefused("ledger write made no progress")
        view = view[written:]


def _fsync_directory(path: Path) -> None:
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def ensure_ledger_location(path: Path, repository: Path) -> None:
    """Refuse a ledger whose path or symlink target lies inside the repository."""
    roots = {Path(os.path.abspath(repository)), Path(os.path.realpath(repository))}
    candidates = {Path(os.path.abspath(path)), Path(os.path.realpath(path))}
    if any(candidate.is_relative_to(root) for candidate in candidates for root in roots):
        raise LedgerRefused(f"ledger must be outside the repository: {path}")


def init_ledger(path: Path, header: MissionHeader) -> None:
    """Create a new ledger with its canonical header; never overwrite one."""
    try:
        header.validate()
    except ValueError as exc:
        raise LedgerRefused(f"invalid mission header: {exc}") from exc
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise LedgerRefused(f"ledger already exists: {path}") from exc
    try:
        _write_all(descriptor, _dump(header.to_json()))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    _fsync_directory(path)


def _parse_header(document: Any) -> MissionHeader:
    if not isinstance(document, dict) or set(document) != _HEADER_KEYS:
        raise LedgerRefused("ledger header keys are not canonical")
    version = document["ledger_version"]
    if document["type"] != "mission" or not _is_int(version) or version != LEDGER_VERSION:
        raise LedgerRefused("ledger header type or version is not supported")
    policy = document["policy"]
    if not isinstance(policy, dict) or set(policy) != _POLICY_KEYS:
        raise LedgerRefused("ledger policy keys are not canonical")
    try:
        header = MissionHeader(
            mission_id=document["mission_id"],
            work_record=document["work_record"],
            repository=document["repository"],
            base_sha=document["base_sha"],
            authorization=document["authorization"],
            prior_calls=document["prior_calls"],
            policy=ExecutionPolicy(**policy),
            created_at=document["created_at"],
        )
        header.validate()
    except (TypeError, ValueError) as exc:
        raise LedgerRefused(f"invalid ledger header: {exc}") from exc
    return header


def _parse_reservation(document: dict[str, Any], expected_call: int) -> Reservation:
    if set(document) != _RESERVATION_KEYS:
        raise LedgerRefused("reservation keys are not canonical")
    if not _is_int(document["call"]) or document["call"] != expected_call:
        raise LedgerRefused(f"reservation call must be {expected_call}")
    for name in ("base_sha", "candidate_sha"):
        if not isinstance(document[name], str) or not SHA_PATTERN.match(document[name]):
            raise LedgerRefused(f"reservation {name} is not a full SHA")
    if not isinstance(document["started_at"], str) or not TIMESTAMP_PATTERN.match(
        document["started_at"]
    ):
        raise LedgerRefused("reservation started_at is invalid")
    return Reservation(
        document["call"], document["base_sha"], document["candidate_sha"], document["started_at"]
    )


def _parse_result(document: dict[str, Any], expected_call: int) -> ResultRecord:
    if set(document) != _RESULT_KEYS:
        raise LedgerRefused("result keys are not canonical")
    duration = document["duration_s"]
    status, verdict = document["status"], document["verdict"]
    valid = (
        _is_int(document["call"])
        and document["call"] == expected_call
        and isinstance(status, str)
        and status in RESULT_STATUSES
        and (verdict is None or (isinstance(verdict, str) and verdict in VERDICTS))
        and (document["exit_code"] is None or _is_int(document["exit_code"]))
        and _is_duration(duration)
        and (
            document["tokens"] is None or (_is_int(document["tokens"]) and document["tokens"] >= 0)
        )
        and isinstance(document["run_dir"], str)
        and isinstance(document["finished_at"], str)
        and TIMESTAMP_PATTERN.match(document["finished_at"]) is not None
    )
    if not valid:
        raise LedgerRefused(f"result for call {expected_call} is invalid")
    return ResultRecord(
        call=document["call"],
        status=document["status"],
        verdict=document["verdict"],
        exit_code=document["exit_code"],
        duration_s=float(duration),
        tokens=document["tokens"],
        run_dir=document["run_dir"],
        finished_at=document["finished_at"],
    )


class Ledger:
    def __init__(self, descriptor: int, content: bytes) -> None:
        self._descriptor = descriptor
        self.reservations: list[Reservation] = []
        self.results: list[ResultRecord] = []
        if not content.endswith(b"\n"):
            raise LedgerRefused("ledger is empty or truncated")
        try:
            documents = [parse_strict_json(line) for line in content.decode().splitlines()]
        except (UnicodeDecodeError, StrictJSONError) as exc:
            raise LedgerRefused(f"ledger is malformed: {exc}") from exc
        try:
            self._load(documents)
        except LedgerRefused:
            raise
        except (TypeError, ValueError, KeyError, AttributeError, ArithmeticError) as exc:
            raise LedgerRefused(f"ledger is malformed: {exc}") from exc

    def _load(self, documents: list[Any]) -> None:
        self.header = _parse_header(documents[0])
        for document in documents[1:]:
            if not isinstance(document, dict):
                raise LedgerRefused("ledger line is not an object")
            if document.get("type") == "reservation":
                if self._open_reservation() is not None:
                    raise LedgerRefused("reservation recorded before the previous result")
                self.reservations.append(_parse_reservation(document, self._next_call()))
            elif document.get("type") == "result":
                open_reservation = self._open_reservation()
                if open_reservation is None:
                    raise LedgerRefused("result recorded without a reservation")
                self.results.append(_parse_result(document, open_reservation.call))
            else:
                raise LedgerRefused(f"unknown ledger line type {document.get('type')!r}")

    def _next_call(self) -> int:
        return self.header.prior_calls + len(self.reservations) + 1

    def _open_reservation(self) -> Reservation | None:
        if len(self.reservations) > len(self.results):
            return self.reservations[-1]
        return None

    @property
    def consumed_calls(self) -> int:
        return self.header.prior_calls + len(self.reservations)

    def ensure_can_call(
        self,
        *,
        mission_id: str,
        policy: ExecutionPolicy,
        repository: str,
        candidate_sha: str,
    ) -> None:
        header = self.header
        if mission_id != header.mission_id:
            raise LedgerRefused(f"mission {mission_id!r} differs from {header.mission_id!r}")
        if policy != header.policy:
            raise LedgerRefused("execution policy differs from the ledger policy")
        if repository != header.repository:
            raise LedgerRefused(f"repository {repository!r} differs from the ledger")
        if self._open_reservation() is not None:
            raise LedgerRefused("previous call has a reservation without a result")
        if self.consumed_calls >= header.policy.max_calls:
            raise LedgerRefused(
                f"call limit reached: {self.consumed_calls} of {header.policy.max_calls}"
            )
        if self.results and self.results[-1].status != "ACCEPTED":
            raise LedgerRefused(
                f"previous call was not accepted ({self.results[-1].status}); "
                "a human decision and a new ledger are required"
            )
        changes = [result for result in self.results if result.verdict == "CHANGES_REQUESTED"]
        if len(changes) > header.policy.max_correction_rounds:
            raise LedgerRefused(
                f"correction rounds exhausted after {len(changes)} CHANGES_REQUESTED"
            )
        if (
            self.results
            and self.results[-1].verdict == "CHANGES_REQUESTED"
            and self.reservations[-1].candidate_sha == candidate_sha
        ):
            raise LedgerRefused("the same candidate was already reviewed with CHANGES_REQUESTED")

    def _append(self, document: dict[str, Any]) -> None:
        os.lseek(self._descriptor, 0, os.SEEK_END)
        _write_all(self._descriptor, _dump(document))
        os.fsync(self._descriptor)

    def reserve(self, *, base_sha: str, candidate_sha: str, started_at: str) -> int:
        reservation = Reservation(self._next_call(), base_sha, candidate_sha, started_at)
        self._append({"type": "reservation", **asdict(reservation)})
        self.reservations.append(reservation)
        return reservation.call

    def record_result(self, result: ResultRecord) -> None:
        open_reservation = self._open_reservation()
        if open_reservation is None or open_reservation.call != result.call:
            raise LedgerRefused(f"no open reservation for call {result.call}")
        document = {"type": "result", **asdict(result)}
        _parse_result(document, open_reservation.call)
        self._append(document)
        self.results.append(result)


@contextmanager
def open_ledger(path: Path) -> Iterator[Ledger]:
    """Open an existing ledger under an exclusive lock held until exit."""
    try:
        descriptor = os.open(path, os.O_RDWR)
    except FileNotFoundError as exc:
        raise LedgerRefused(f"ledger does not exist: {path}; run init first") from exc
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LedgerRefused(f"ledger is locked by another invocation: {path}") from exc
        chunks = []
        while chunk := os.read(descriptor, 65536):
            chunks.append(chunk)
        yield Ledger(descriptor, b"".join(chunks))
    finally:
        os.close(descriptor)
