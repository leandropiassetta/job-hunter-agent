"""Isolated resume text extraction (ADR-0025) with fictitious documents."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import threading
import time
import zipfile
from typing import Any

import pytest
from pypdf import PdfWriter
from tests.resume_documents import (
    content_types,
    docx,
    docx_of_size,
    paragraphs_xml,
    pdf,
    pdf_of_size,
    relationships,
)

from job_hunter.infrastructure import resume_document as module
from job_hunter.infrastructure.resume_document import (
    DEFAULT_LIMITS,
    DOCX_MEDIA_TYPE,
    PDF_MEDIA_TYPE,
    ExtractionLimits,
    RefusalCode,
    ResumeDocumentRefusedError,
    extract_in_child,
    extract_resume_text,
    normalize_text,
    run_isolated,
)

_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _refusal(media_type: str, data: bytes, limits: ExtractionLimits = DEFAULT_LIMITS) -> str:
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        extract_in_child(media_type, data, limits)
    return raised.value.code.value


def _child_refusal(media_type: Any, data: bytes) -> str:
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        extract_resume_text(media_type, data)
    return raised.value.code.value


# --- extraction through the isolated child ---------------------------------


def test_pdf_text_is_extracted_in_the_child() -> None:
    extracted = extract_resume_text(
        PDF_MEDIA_TYPE,
        pdf([["Pessoa Ficticia", "Backend Engineer"], ["Empresa Ficticia"]]),
    )

    assert extracted.media_type == PDF_MEDIA_TYPE
    assert extracted.text == "Pessoa Ficticia\nBackend Engineer\n\nEmpresa Ficticia"
    assert extracted.page_count == 2


def test_docx_text_keeps_paragraphs_tables_tabs_and_breaks() -> None:
    document = (
        f"<w:document {_W}><w:body>"
        "<w:p><w:r><w:t>Pessoa</w:t><w:tab/><w:t>Ficticia</w:t></w:r></w:p>"
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Celula</w:t><w:br/><w:t>linha</w:t></w:r></w:p>"
        "</w:tc></w:tr></w:tbl>"
        '<w:p><w:r><w:t xml:space="preserve">Python  </w:t></w:r></w:p>'
        "</w:body></w:document>"
    ).encode()

    extracted = extract_resume_text(DOCX_MEDIA_TYPE, docx(document))

    assert extracted.text == "Pessoa\tFicticia\nCelula\nlinha\nPython"
    assert extracted.page_count is None


@pytest.mark.parametrize(
    ("media_type", "data", "code"),
    [
        (DOCX_MEDIA_TYPE, pdf([["Pessoa Ficticia"]]), "type_mismatch"),
        (PDF_MEDIA_TYPE, docx(), "type_mismatch"),
        (PDF_MEDIA_TYPE, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 binary doc", "unsupported_type"),
        (DOCX_MEDIA_TYPE, b"plain text resume", "unsupported_type"),
        (PDF_MEDIA_TYPE, b"%PDF-1.4\nnot really a pdf", "unreadable"),
        (DOCX_MEDIA_TYPE, b"PK\x03\x04 truncated archive", "unreadable"),
    ],
)
def test_wrong_or_damaged_documents_are_refused_by_the_child(
    media_type: str, data: bytes, code: str
) -> None:
    assert _child_refusal(media_type, data) == code


def test_encrypted_and_textless_pdfs_are_refused() -> None:
    encrypted = PdfWriter()
    encrypted.add_blank_page(612, 792)
    encrypted.encrypt("", "fictitious-owner-password", algorithm="RC4-128")
    encrypted_bytes = io.BytesIO()
    encrypted.write(encrypted_bytes)
    blank = PdfWriter()
    blank.add_blank_page(612, 792)
    blank_bytes = io.BytesIO()
    blank.write(blank_bytes)

    assert _child_refusal(PDF_MEDIA_TYPE, encrypted_bytes.getvalue()) == "encrypted"
    assert _child_refusal(PDF_MEDIA_TYPE, blank_bytes.getvalue()) == "no_text"


# --- package inspection --------------------------------------------------------


_MACRO_TYPE = "application/vnd.ms-word.document.macroEnabled.main+xml"
_VBA_RELATION = (
    '<Relationship Id="rId9" Type="http://schemas.microsoft.com/office/2006/relationships/'
    'vbaProject" Target="vbaProject.bin"/>'
)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        pytest.param(
            docx(types=content_types(main_parts=()), extra=[]),
            "invalid_package",
            id="no-main-document",
        ),
        pytest.param(
            docx(
                types=content_types(
                    main_parts=(),
                    extra=f'<Override PartName="/word/document.xml" ContentType="{_MACRO_TYPE}"/>',
                )
            ),
            "macro_enabled",
            id="docm",
        ),
        pytest.param(
            docx(extra=[("word/vbaProject.bin", b"fictitious macro")]),
            "macro_enabled",
            id="vba-part-with-plain-main-type",
        ),
        pytest.param(
            docx(extra=[("customXml/VBADATA.XML", b"<x/>")]),
            "macro_enabled",
            id="vba-data-any-path-any-case",
        ),
        pytest.param(
            docx(rels=relationships(_VBA_RELATION)),
            "macro_enabled",
            id="vba-relationship",
        ),
        pytest.param(
            docx(
                types=content_types(
                    extra='<Default Extension="bin" '
                    'ContentType="application/vnd.ms-office.vbaProject"/>'
                )
            ),
            "macro_enabled",
            id="vba-default-content-type",
        ),
        pytest.param(
            docx(types=content_types(main_parts=("/word/document.xml", "/word/other.xml"))),
            "invalid_package",
            id="two-main-documents",
        ),
        pytest.param(
            docx(types=content_types(main_parts=("/word/other.xml",))),
            "invalid_package",
            id="main-document-elsewhere",
        ),
        pytest.param(
            docx(extra=[("WORD/document.xml", paragraphs_xml(["Outra Pessoa"]))]),
            "invalid_package",
            id="duplicate-name-by-case",
        ),
        pytest.param(
            docx(
                (
                    '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa">]>'
                    f"<w:document {_W}><w:body><w:p><w:r><w:t>&a;</w:t></w:r></w:p>"
                    "</w:body></w:document>"
                ).encode()
            ),
            "forbidden_xml",
            id="doctype-entity",
        ),
        pytest.param(
            docx(rels=b'<!DOCTYPE r SYSTEM "http://example.test/r.dtd"><Relationships/>'),
            "forbidden_xml",
            id="doctype-in-relationships",
        ),
        pytest.param(docx(paragraphs_xml([])), "no_text", id="empty-document"),
    ],
)
def test_docx_package_is_inspected_as_a_whole(data: bytes, code: str) -> None:
    assert _refusal(DOCX_MEDIA_TYPE, data) == code


def test_duplicate_entry_names_are_refused() -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types())
        archive.writestr("word/document.xml", paragraphs_xml(["Pessoa Ficticia"]))
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr("word/document.xml", paragraphs_xml(["Outra Pessoa"]))

    assert _refusal(DOCX_MEDIA_TYPE, out.getvalue()) == "invalid_package"


def test_a_declared_size_smaller_than_the_content_is_not_trusted() -> None:
    real = paragraphs_xml(["Pessoa Ficticia"], padding=4096)
    data = bytearray(docx(real))
    archive = zipfile.ZipFile(io.BytesIO(bytes(data)))
    info = archive.getinfo("word/document.xml")
    # Rewrite the uncompressed size in the local and central headers.
    declared = (64).to_bytes(4, "little")
    actual = info.file_size.to_bytes(4, "little")
    local = info.header_offset + 22
    assert data[local : local + 4] == actual
    data[local : local + 4] = declared
    for position in range(len(data) - 4):
        if data[position : position + 4] == b"PK\x01\x02":
            name_length = int.from_bytes(data[position + 28 : position + 30], "little")
            name = bytes(data[position + 46 : position + 46 + name_length])
            if name == b"word/document.xml":
                data[position + 24 : position + 28] = declared

    # zipfile stops at the declared size and fails the CRC: never the real size.
    with pytest.raises(zipfile.BadZipFile):
        extract_in_child(DOCX_MEDIA_TYPE, bytes(data), DEFAULT_LIMITS)
    assert _child_refusal(DOCX_MEDIA_TYPE, bytes(data)) == "unreadable"


def test_a_decompression_bomb_is_refused_without_reading_it() -> None:
    bomb = docx(extra=[("word/media/bomb.bin", b"\0" * (64 * 1024 * 1024))])

    assert len(bomb) < DEFAULT_LIMITS.document_bytes
    assert _refusal(DOCX_MEDIA_TYPE, bomb) == "archive_limits"


# --- boundary matrix: the maximum is accepted, the next value refused -----------


_LIMITS = DEFAULT_LIMITS
_BASE_ENTRIES = 3  # [Content_Types].xml, _rels/.rels and word/document.xml


def _fillers(count: int) -> list[tuple[str, bytes]]:
    return [(f"word/media/f{index}.bin", b"") for index in range(count)]


def _total_size_docx(total: int) -> bytes:
    document = paragraphs_xml(["Pessoa Ficticia"])
    known = len(content_types()) + len(relationships()) + len(document)
    return docx(document, extra=[("word/media/zeros.bin", b"\0" * (total - known))])


def _document_part_docx(size: int) -> bytes:
    base = len(paragraphs_xml(["Pessoa Ficticia"]))
    return docx(paragraphs_xml(["Pessoa Ficticia"], padding=size - base))


@pytest.mark.parametrize(
    ("build", "media_type", "maximum", "code"),
    [
        pytest.param(
            lambda size: pdf_of_size(size, ["Pessoa Ficticia"]),
            PDF_MEDIA_TYPE,
            _LIMITS.document_bytes,
            "too_large",
            id="pdf-document-bytes",
        ),
        pytest.param(
            lambda size: docx_of_size(size, ["Pessoa Ficticia"]),
            DOCX_MEDIA_TYPE,
            _LIMITS.document_bytes,
            "too_large",
            id="docx-document-bytes",
        ),
        pytest.param(
            lambda pages: pdf([[f"Pagina {index}"] for index in range(pages)]),
            PDF_MEDIA_TYPE,
            _LIMITS.pdf_pages,
            "too_many_pages",
            id="pdf-pages",
        ),
        pytest.param(
            lambda entries: docx(extra=_fillers(entries - _BASE_ENTRIES)),
            DOCX_MEDIA_TYPE,
            _LIMITS.zip_entries,
            "archive_limits",
            id="zip-entries",
        ),
        pytest.param(
            _total_size_docx,
            DOCX_MEDIA_TYPE,
            _LIMITS.zip_total_bytes,
            "archive_limits",
            id="zip-total-bytes",
        ),
        pytest.param(
            _document_part_docx,
            DOCX_MEDIA_TYPE,
            _LIMITS.xml_part_bytes,
            "archive_limits",
            id="xml-part-bytes",
        ),
        pytest.param(
            lambda characters: docx(paragraphs_xml(["a" * characters])),
            DOCX_MEDIA_TYPE,
            _LIMITS.text_characters,
            "text_too_long",
            id="text-characters",
        ),
    ],
)
def test_each_limit_accepts_its_maximum_and_refuses_the_next(
    build: Any, media_type: str, maximum: int, code: str
) -> None:
    accepted = build(maximum)
    refused = build(maximum + 1)

    text, _ = extract_in_child(media_type, accepted, _LIMITS)
    assert text
    assert _refusal(media_type, refused) == code


def test_the_parent_refuses_an_oversized_document_before_starting_a_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_child(*_: object, **__: object) -> None:
        raise AssertionError("a child must not start")

    monkeypatch.setattr(module, "run_isolated", no_child)

    assert (
        _child_refusal(PDF_MEDIA_TYPE, pdf_of_size(_LIMITS.document_bytes + 1, ["Pessoa"]))
        == "too_large"
    )


def test_text_normalization_is_minimal_and_deterministic() -> None:
    raw = "Pessoa\r\nFicticia  \rLinha\x00\x07 com\tcontrole\x0c\n\n\n\n\nFim\x85  "

    assert normalize_text(raw) == "Pessoa\nFicticia\nLinha com\tcontrole\n\nFim"


# --- isolation ------------------------------------------------------------------


class _RecordingPopen(subprocess.Popen[bytes]):
    created: list[subprocess.Popen[bytes]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _RecordingPopen.created.append(self)


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[bytes]]:
    _RecordingPopen.created = []
    monkeypatch.setattr(subprocess, "Popen", _RecordingPopen)
    return _RecordingPopen.created


def test_the_child_receives_no_environment_from_the_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JOB_HUNTER_FICTITIOUS_SECRET", "fictitious-secret-value")
    code = "import json, os, sys; sys.stdout.write(json.dumps(dict(os.environ)))"

    output, returncode = run_isolated(code, [], b"", wall_seconds=10, max_output_bytes=65536)

    environment = json.loads(output)
    assert returncode == 0
    assert "JOB_HUNTER_FICTITIOUS_SECRET" not in environment
    assert "fictitious-secret-value" not in output.decode()


def test_the_wall_deadline_kills_and_reaps_the_child(
    recorded: list[subprocess.Popen[bytes]],
) -> None:
    started = time.monotonic()
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        run_isolated(
            "import time; time.sleep(60)", [], b"", wall_seconds=0.5, max_output_bytes=1024
        )

    assert raised.value.code is RefusalCode.PROCESSING_LIMIT
    assert time.monotonic() - started < 10
    assert [process.returncode is not None for process in recorded] == [True]


def test_unbounded_output_is_cut_at_the_limit_and_the_child_reaped(
    recorded: list[subprocess.Popen[bytes]],
) -> None:
    code = "import sys\nwhile True: sys.stdout.buffer.write(b'x' * 65536)"
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        run_isolated(code, [], b"", wall_seconds=10, max_output_bytes=1024 * 1024)

    assert raised.value.code is RefusalCode.UNREADABLE
    assert [process.returncode is not None for process in recorded] == [True]


def test_output_at_the_limit_is_read_and_the_next_byte_refused() -> None:
    limit = _LIMITS.output_bytes
    code = "import sys; sys.stdout.buffer.write(b'x' * int(sys.argv[1]))"

    output, returncode = run_isolated(
        code, [str(limit)], b"", wall_seconds=10, max_output_bytes=limit
    )
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        run_isolated(code, [str(limit + 1)], b"", wall_seconds=10, max_output_bytes=limit)

    assert (len(output), returncode) == (limit, 0)
    assert raised.value.code is RefusalCode.UNREADABLE


def test_a_child_that_does_not_read_its_input_does_not_block_the_parent() -> None:
    output, returncode = run_isolated(
        "print('ok')", [], b"x" * (4 * 1024 * 1024), wall_seconds=10, max_output_bytes=1024
    )

    assert (output.strip(), returncode) == (b"ok", 0)


_LIMITED_CHILD = (
    "import sys; sys.path.insert(0, sys.argv[1]); "
    "from job_hunter.infrastructure.resume_document import ExtractionLimits, "
    "apply_child_limits; apply_child_limits(ExtractionLimits(cpu_seconds=1, "
    "memory_bytes=256 * 1024 * 1024)); "
)


def test_the_cpu_limit_terminates_the_child() -> None:
    output, returncode = run_isolated(
        _LIMITED_CHILD + "\nwhile True: pass",
        [module._SOURCE_ROOT],
        b"",
        wall_seconds=20,
        max_output_bytes=1024,
    )

    assert returncode < 0
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        module._parse_child_output(PDF_MEDIA_TYPE, output, returncode, _LIMITS)
    assert raised.value.code is RefusalCode.PROCESSING_LIMIT


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS is enforced on Linux only")
def test_the_memory_limit_stops_the_child() -> None:
    output, returncode = run_isolated(
        _LIMITED_CHILD + "data = bytearray(1024 * 1024 * 1024)",
        [module._SOURCE_ROOT],
        b"",
        wall_seconds=20,
        max_output_bytes=1024,
    )

    assert returncode != 0
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        module._parse_child_output(PDF_MEDIA_TYPE, output, returncode, _LIMITS)
    assert raised.value.code in {RefusalCode.UNREADABLE, RefusalCode.PROCESSING_LIMIT}


@pytest.mark.parametrize(
    ("output", "returncode", "code"),
    [
        (b"", 3, RefusalCode.UNREADABLE),
        (b"not json", 0, RefusalCode.UNREADABLE),
        (b'{"text": "x", "unexpected": 1}', 0, RefusalCode.UNREADABLE),
        (b'{"text": ""}', 0, RefusalCode.UNREADABLE),
        (b'{"refused": "encrypted"}', 0, RefusalCode.ENCRYPTED),
        (json.dumps({"text": "a" * 100_001}).encode(), 0, RefusalCode.TEXT_TOO_LONG),
    ],
)
def test_the_parent_validates_the_child_answer(
    output: bytes, returncode: int, code: RefusalCode
) -> None:
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        module._parse_child_output(PDF_MEDIA_TYPE, output, returncode, _LIMITS)

    assert raised.value.code is code


def test_a_full_semaphore_refuses_immediately() -> None:
    slots = threading.BoundedSemaphore(2)
    slots.acquire()
    slots.acquire()
    started = time.monotonic()
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        extract_resume_text(PDF_MEDIA_TYPE, pdf([["Pessoa Ficticia"]]), slots=slots)

    assert raised.value.code is RefusalCode.BUSY
    assert time.monotonic() - started < 0.5


def test_the_production_bootstrap_imports_from_the_source_root() -> None:
    # A child without site-packages for the project still imports it from the
    # source root passed by the parent, as in the image (PYTHONPATH=/app/src).
    probe = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "import job_hunter.infrastructure.resume_document as m; print(m.__file__)"
    )
    output, returncode = run_isolated(
        probe, [module._SOURCE_ROOT], b"", wall_seconds=20, max_output_bytes=4096
    )

    assert returncode == 0
    assert output.decode().strip().startswith(module._SOURCE_ROOT)


# --- the DOCTYPE check and the parser see the same characters (F20C-007) --------


_ENTITY_DOCUMENT = (
    '<?xml version="1.0" encoding="{encoding}"?><!DOCTYPE d [<!ENTITY a "Pessoa Ficticia">]>'
    f"<w:document {_W}><w:body><w:p><w:r><w:t>&a;</w:t></w:r></w:p></w:body></w:document>"
)
_ENCODINGS = ["utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-le", "utf-32-be"]


@pytest.mark.parametrize("encoding", _ENCODINGS)
@pytest.mark.parametrize("part", ["types", "rels", "document"])
def test_xml_in_other_encodings_is_refused_in_every_part(part: str, encoding: str) -> None:
    entity = _ENTITY_DOCUMENT.format(encoding=encoding).encode(encoding)
    plain = {
        "types": content_types().replace(b'<?xml version="1.0"?>', b""),
        "rels": relationships().replace(b'<?xml version="1.0"?>', b""),
        "document": paragraphs_xml(["Pessoa Ficticia"]),
    }
    with_doctype = {
        "types": docx(types=entity),
        "rels": docx(rels=entity),
        "document": docx(entity),
    }
    without_doctype = {
        "types": docx(types=plain["types"].decode().encode(encoding)),
        "rels": docx(rels=plain["rels"].decode().encode(encoding)),
        "document": docx(plain["document"].decode().encode(encoding)),
    }

    assert _refusal(DOCX_MEDIA_TYPE, with_doctype[part]) == "forbidden_xml"
    assert _refusal(DOCX_MEDIA_TYPE, without_doctype[part]) == "forbidden_xml"


def test_utf8_parts_are_read_as_utf8_whatever_they_declare() -> None:
    declared_utf16 = paragraphs_xml(["Pessoa Ficticia com acentuacao: Joao"])
    declared = b'<?xml version="1.0" encoding="UTF-16"?>' + declared_utf16
    with_bom = b"\xef\xbb\xbf" + paragraphs_xml(["Pessoa Ficticia"])

    assert extract_in_child(DOCX_MEDIA_TYPE, docx(declared), DEFAULT_LIMITS)[0] == (
        "Pessoa Ficticia com acentuacao: Joao"
    )
    assert extract_in_child(DOCX_MEDIA_TYPE, docx(with_bom), DEFAULT_LIMITS)[0] == "Pessoa Ficticia"


# --- the parent never reads beyond limit + 1 bytes (F20C-002) -------------------


@pytest.fixture
def bytes_read(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    sizes: list[int] = []
    original = os.read

    def counting_read(fd: int, length: int) -> bytes:
        chunk = original(fd, length)
        sizes.append(len(chunk))
        return chunk

    monkeypatch.setattr(os, "read", counting_read)
    return sizes


@pytest.mark.parametrize("limit", [1, 1000, 65536, 65537, _LIMITS.output_bytes])
def test_unbounded_output_is_read_up_to_exactly_one_byte_beyond_the_limit(
    bytes_read: list[int], limit: int
) -> None:
    code = "import sys\nwhile True: sys.stdout.buffer.write(b'x' * 65536)"
    with pytest.raises(ResumeDocumentRefusedError) as raised:
        run_isolated(code, [], b"", wall_seconds=10, max_output_bytes=limit)

    assert raised.value.code is RefusalCode.UNREADABLE
    assert sum(bytes_read) == limit + 1


def test_output_at_the_limit_is_read_completely_and_nothing_more(
    bytes_read: list[int],
) -> None:
    limit = 65537
    code = "import sys; sys.stdout.buffer.write(b'x' * int(sys.argv[1]))"

    output, _ = run_isolated(code, [str(limit)], b"", wall_seconds=10, max_output_bytes=limit)

    assert len(output) == sum(bytes_read) == limit
