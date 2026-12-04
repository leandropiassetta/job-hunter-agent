"""Isolated local extraction of resume text from PDF and DOCX (ADR-0025).

Documents are untrusted input. Every parse runs in a dedicated child process
with an empty environment, its own CPU, file-size and (on Linux) memory limits,
a wall-clock deadline enforced by the parent and a bounded output. The API
process only validates sizes, starts the child and validates its answer. The
document bytes are never persisted or logged, and errors carry fixed codes
without document content.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import selectors
import subprocess
import sys
import threading
import time
import zipfile
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import IO, Final, Literal
from xml.etree import ElementTree

from pydantic import BaseModel, ConfigDict, ValidationError

PDF_MEDIA_TYPE: Final = "application/pdf"
DOCX_MEDIA_TYPE: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ResumeMediaType = Literal[
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
]

MAX_RESUME_DOCUMENT_BYTES: Final = 2 * 1024 * 1024
MAX_CONCURRENT_EXTRACTIONS: Final = 2


class RefusalCode(StrEnum):
    """Why a document was refused. Values never contain document content."""

    INVALID_BASE64 = "invalid_base64"
    UNSUPPORTED_TYPE = "unsupported_type"
    TYPE_MISMATCH = "type_mismatch"
    ENCRYPTED = "encrypted"
    MACRO_ENABLED = "macro_enabled"
    INVALID_PACKAGE = "invalid_package"
    TOO_LARGE = "too_large"
    TOO_MANY_PAGES = "too_many_pages"
    ARCHIVE_LIMITS = "archive_limits"
    FORBIDDEN_XML = "forbidden_xml"
    NO_TEXT = "no_text"
    TEXT_TOO_LONG = "text_too_long"
    PROCESSING_LIMIT = "processing_limit"
    UNREADABLE = "unreadable"
    BUSY = "busy"


class ResumeDocumentRefusedError(Exception):
    """A resume document was refused; nothing was stored."""

    def __init__(self, code: RefusalCode) -> None:
        super().__init__(code.value)
        self.code = code


@dataclass(frozen=True)
class ExtractionLimits:
    """Versioned limits of ADR-0025; tests pass smaller values."""

    document_bytes: int = MAX_RESUME_DOCUMENT_BYTES
    pdf_pages: int = 20
    zip_entries: int = 200
    zip_total_bytes: int = 20 * 1024 * 1024
    xml_part_bytes: int = 10 * 1024 * 1024
    text_characters: int = 100_000
    wall_seconds: float = 10.0
    cpu_seconds: int = 10
    memory_bytes: int = 512 * 1024 * 1024

    @property
    def output_bytes(self) -> int:
        # UTF-8 JSON without ASCII escapes: at most 4 bytes per character of
        # the longest accepted text, plus the envelope.
        return 4 * self.text_characters + 1024


DEFAULT_LIMITS: Final = ExtractionLimits()


@dataclass(frozen=True)
class ExtractedResumeText:
    media_type: ResumeMediaType
    text: str
    page_count: int | None


class _ChildResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    text: str | None = None
    page_count: int | None = None
    refused: RefusalCode | None = None


# The package root: the child adds it to sys.path itself because ``-I``
# ignores PYTHONPATH, which is how the image exposes /app/src.
_SOURCE_ROOT: Final = str(Path(__file__).resolve().parents[2])
_BOOTSTRAP: Final = (
    "import sys; sys.path.insert(0, sys.argv[1]); "
    "from job_hunter.infrastructure.resume_document import child_main; "
    "child_main(sys.argv[2])"
)
_slots = threading.BoundedSemaphore(MAX_CONCURRENT_EXTRACTIONS)


def extract_resume_text(
    media_type: ResumeMediaType,
    document: bytes,
    *,
    limits: ExtractionLimits = DEFAULT_LIMITS,
    slots: threading.BoundedSemaphore | None = None,
) -> ExtractedResumeText:
    """Extract the text of a resume document in an isolated child process."""
    if len(document) > limits.document_bytes:
        raise ResumeDocumentRefusedError(RefusalCode.TOO_LARGE)
    semaphore = _slots if slots is None else slots
    if not semaphore.acquire(blocking=False):
        raise ResumeDocumentRefusedError(RefusalCode.BUSY)
    try:
        config = json.dumps({"media_type": media_type, "limits": asdict(limits)})
        output, returncode = run_isolated(
            _BOOTSTRAP,
            [_SOURCE_ROOT, config],
            document,
            wall_seconds=limits.wall_seconds,
            max_output_bytes=limits.output_bytes,
        )
    finally:
        semaphore.release()
    return _parse_child_output(media_type, output, returncode, limits)


def _parse_child_output(
    media_type: ResumeMediaType,
    output: bytes,
    returncode: int,
    limits: ExtractionLimits,
) -> ExtractedResumeText:
    if returncode < 0:
        # Terminated by a signal: the CPU limit (SIGXCPU or SIGKILL).
        raise ResumeDocumentRefusedError(RefusalCode.PROCESSING_LIMIT)
    if returncode != 0:
        raise ResumeDocumentRefusedError(RefusalCode.UNREADABLE)
    try:
        result = _ChildResult.model_validate_json(output)
    except ValidationError:
        raise ResumeDocumentRefusedError(RefusalCode.UNREADABLE) from None
    if result.refused is not None:
        raise ResumeDocumentRefusedError(result.refused)
    if result.text is None or not result.text:
        raise ResumeDocumentRefusedError(RefusalCode.UNREADABLE)
    if len(result.text) > limits.text_characters:
        raise ResumeDocumentRefusedError(RefusalCode.TEXT_TOO_LONG)
    return ExtractedResumeText(
        media_type=media_type, text=result.text, page_count=result.page_count
    )


def run_isolated(
    code: str,
    arguments: list[str],
    stdin: bytes,
    *,
    wall_seconds: float,
    max_output_bytes: int,
) -> tuple[bytes, int]:
    """Run ``python -I -c code`` with an empty environment and bounded output.

    The input is written by a helper thread; the output is read under a single
    wall-clock deadline and never beyond ``max_output_bytes + 1`` bytes. On any
    early exit the child is killed and reaped. stderr is discarded.
    """
    process = subprocess.Popen(  # noqa: S603 - fixed interpreter and code
        [sys.executable, "-I", "-c", code, *arguments],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={},
        close_fds=True,
    )
    assert process.stdin is not None and process.stdout is not None
    writer = threading.Thread(target=_feed, args=(process.stdin, stdin), daemon=True)
    writer.start()
    deadline = time.monotonic() + wall_seconds
    chunks: list[bytes] = []
    size = 0
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ResumeDocumentRefusedError(RefusalCode.PROCESSING_LIMIT)
                if not selector.select(remaining):
                    continue
                # Never ask for more than the first byte beyond the limit.
                chunk = os.read(process.stdout.fileno(), min(65536, max_output_bytes + 1 - size))
                if not chunk:
                    break
                size += len(chunk)
                if size > max_output_bytes:
                    raise ResumeDocumentRefusedError(RefusalCode.UNREADABLE)
                chunks.append(chunk)
        try:
            returncode = process.wait(timeout=max(deadline - time.monotonic(), 0.001))
        except subprocess.TimeoutExpired:
            raise ResumeDocumentRefusedError(RefusalCode.PROCESSING_LIMIT) from None
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdout.close()
        writer.join()
    return b"".join(chunks), returncode


def _feed(pipe: IO[bytes], data: bytes) -> None:
    # The child may exit or be killed before reading everything.
    with contextlib.suppress(OSError):
        pipe.write(data)
    with contextlib.suppress(OSError):
        pipe.close()


# --- child process -------------------------------------------------------


def child_main(config_json: str) -> None:
    """Entry point of the isolated child: limits, extraction, JSON answer."""
    config = json.loads(config_json)
    limits = ExtractionLimits(**config["limits"])
    apply_child_limits(limits)
    data = sys.stdin.buffer.read(limits.document_bytes + 1)
    answer: dict[str, object]
    try:
        text, page_count = extract_in_child(config["media_type"], data, limits)
        answer = {"text": text, "page_count": page_count}
    except ResumeDocumentRefusedError as error:
        answer = {"refused": error.code.value}
    except Exception:  # noqa: BLE001 - any parser defect is a refusal
        answer = {"refused": RefusalCode.UNREADABLE.value}
    sys.stdout.buffer.write(json.dumps(answer, ensure_ascii=False).encode("utf-8"))
    sys.stdout.buffer.flush()


def apply_child_limits(limits: ExtractionLimits) -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (limits.cpu_seconds, limits.cpu_seconds + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (limits.memory_bytes, limits.memory_bytes))


def extract_in_child(
    media_type: str, data: bytes, limits: ExtractionLimits
) -> tuple[str, int | None]:
    if len(data) > limits.document_bytes:
        raise ResumeDocumentRefusedError(RefusalCode.TOO_LARGE)
    if data.startswith(b"%PDF-"):
        detected = PDF_MEDIA_TYPE
    elif data.startswith(b"PK\x03\x04"):
        detected = DOCX_MEDIA_TYPE
    else:
        raise ResumeDocumentRefusedError(RefusalCode.UNSUPPORTED_TYPE)
    if detected != media_type:
        raise ResumeDocumentRefusedError(RefusalCode.TYPE_MISMATCH)
    if detected == PDF_MEDIA_TYPE:
        raw, page_count = _pdf_text(data, limits)
    else:
        raw, page_count = _docx_text(data, limits), None
    text = normalize_text(raw)
    if not text:
        raise ResumeDocumentRefusedError(RefusalCode.NO_TEXT)
    if len(text) > limits.text_characters:
        raise ResumeDocumentRefusedError(RefusalCode.TEXT_TOO_LONG)
    return text, page_count


_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_BLANK_RUNS = re.compile(r"\n{3,}")


def normalize_text(raw: str) -> str:
    """Unify line breaks, drop control characters and collapse blank runs."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARACTERS.sub("", text)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return _BLANK_RUNS.sub("\n\n", text).strip()


def _pdf_text(data: bytes, limits: ExtractionLimits) -> tuple[str, int]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        raise ResumeDocumentRefusedError(RefusalCode.ENCRYPTED)
    page_count = len(reader.pages)
    if page_count > limits.pdf_pages:
        raise ResumeDocumentRefusedError(RefusalCode.TOO_MANY_PAGES)
    return "\n\n".join(page.extract_text() or "" for page in reader.pages), page_count


_CONTENT_TYPES_PART: Final = "[Content_Types].xml"
_DOCUMENT_PART: Final = "word/document.xml"
_MAIN_DOCUMENT_TYPE: Final = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
_MACRO_MARKERS: Final = ("macroenabled", "vbaproject", "vbadata")
_MACRO_PARTS: Final = frozenset({"vbaproject.bin", "vbadata.xml"})
_CONTENT_TYPES_NS: Final = "{http://schemas.openxmlformats.org/package/2006/content-types}"
_RELATIONSHIPS_NS: Final = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_W: Final = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_DOCTYPE = re.compile(r"<!\s*DOCTYPE", re.IGNORECASE)


def _docx_text(data: bytes, limits: ExtractionLimits) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > limits.zip_entries:
            raise ResumeDocumentRefusedError(RefusalCode.ARCHIVE_LIMITS)
        lowered = [entry.filename.lower() for entry in entries]
        if len(set(lowered)) != len(lowered):
            raise ResumeDocumentRefusedError(RefusalCode.INVALID_PACKAGE)
        if sum(entry.file_size for entry in entries) > limits.zip_total_bytes:
            raise ResumeDocumentRefusedError(RefusalCode.ARCHIVE_LIMITS)
        if any(name.rsplit("/", 1)[-1] in _MACRO_PARTS for name in lowered):
            raise ResumeDocumentRefusedError(RefusalCode.MACRO_ENABLED)
        reader = _BoundedPartReader(archive, limits)
        _check_content_types(reader.xml(_CONTENT_TYPES_PART))
        for entry in entries:
            if entry.filename.lower().endswith(".rels"):
                _check_relationships(reader.xml(entry.filename))
        return _document_text(reader.xml(_DOCUMENT_PART))


class _BoundedPartReader:
    """Reads XML parts without trusting declared sizes, under a total budget."""

    def __init__(self, archive: zipfile.ZipFile, limits: ExtractionLimits) -> None:
        self._archive = archive
        self._limits = limits
        self._consumed = 0

    def xml(self, name: str) -> ElementTree.Element:
        try:
            info = self._archive.getinfo(name)
        except KeyError:
            raise ResumeDocumentRefusedError(RefusalCode.INVALID_PACKAGE) from None
        with self._archive.open(info) as part:
            content = part.read(self._limits.xml_part_bytes + 1)
        if len(content) > self._limits.xml_part_bytes:
            raise ResumeDocumentRefusedError(RefusalCode.ARCHIVE_LIMITS)
        self._consumed += len(content)
        if self._consumed > self._limits.zip_total_bytes:
            raise ResumeDocumentRefusedError(RefusalCode.ARCHIVE_LIMITS)
        # The check and the parser see the same characters: the part is decoded
        # as strict UTF-8 here and the parser receives the decoded text, which
        # pyexpat always reads as UTF-8 whatever the declaration or byte order
        # marks say. UTF-16 and UTF-32 fail the decoding or carry NUL, which
        # XML forbids.
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ResumeDocumentRefusedError(RefusalCode.FORBIDDEN_XML) from None
        if "\x00" in text or _DOCTYPE.search(text):
            raise ResumeDocumentRefusedError(RefusalCode.FORBIDDEN_XML)
        return ElementTree.fromstring(text)


def _check_content_types(root: ElementTree.Element) -> None:
    main_parts: list[str] = []
    for element in root:
        content_type = element.get("ContentType", "")
        if any(marker in content_type.lower() for marker in _MACRO_MARKERS):
            raise ResumeDocumentRefusedError(RefusalCode.MACRO_ENABLED)
        if element.tag == f"{_CONTENT_TYPES_NS}Override" and content_type == _MAIN_DOCUMENT_TYPE:
            main_parts.append(element.get("PartName", ""))
    if main_parts != [f"/{_DOCUMENT_PART}"]:
        raise ResumeDocumentRefusedError(RefusalCode.INVALID_PACKAGE)


def _check_relationships(root: ElementTree.Element) -> None:
    for element in root.iter(f"{_RELATIONSHIPS_NS}Relationship"):
        relationship = (element.get("Type", "") + " " + element.get("Target", "")).lower()
        if any(marker in relationship for marker in _MACRO_MARKERS):
            raise ResumeDocumentRefusedError(RefusalCode.MACRO_ENABLED)


def _document_text(root: ElementTree.Element) -> str:
    lines: list[str] = []

    def walk(node: ElementTree.Element, buffer: list[str] | None) -> None:
        for child in node:
            if child.tag == f"{_W}p":
                paragraph: list[str] = []
                walk(child, paragraph)
                lines.append("".join(paragraph))
            elif buffer is not None and child.tag == f"{_W}t":
                buffer.append(child.text or "")
            elif buffer is not None and child.tag == f"{_W}tab":
                buffer.append("\t")
            elif buffer is not None and child.tag in (f"{_W}br", f"{_W}cr"):
                buffer.append("\n")
            else:
                walk(child, buffer)

    walk(root, None)
    return "\n".join(lines)
