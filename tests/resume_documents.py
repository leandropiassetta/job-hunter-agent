"""Builders of fictitious PDF and DOCX resumes for tests; no binary fixtures."""

from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

DOCX_MAIN_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_CONTENT_TYPES_NS = 'xmlns="http://schemas.openxmlformats.org/package/2006/content-types"'
_RELATIONSHIPS_NS = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
_OFFICE_DOCUMENT = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
)


def pdf(pages: list[list[str]], *, padding: int = 0) -> bytes:
    """A PDF with one Helvetica text line per string; ``padding`` adds bytes."""
    objects: list[str] = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "",  # pages tree, filled below
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    kids: list[int] = []
    for lines in pages:
        content = "BT /F1 12 Tf 72 720 Td 14 TL "
        content += " ".join(f"({_pdf_string(line)}) '" for line in lines) + " ET"
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
        content_ref = len(objects)
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_ref} 0 R /Resources << /Font << /F1 3 0 R >> >> >>"
        )
        kids.append(len(objects))
    references = " ".join(f"{kid} 0 R" for kid in kids)
    objects[1] = f"<< /Type /Pages /Kids [{references}] /Count {len(kids)} >>"
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%" + b"x" * padding + b"\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1"))
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return out.getvalue()


def pdf_of_size(size: int, lines: list[str]) -> bytes:
    """A valid PDF of exactly ``size`` bytes."""
    padding = 0
    while (current := len(pdf([lines], padding=padding))) != size:
        # The startxref offset gains digits as the padding grows.
        padding += size - current
    return pdf([lines], padding=padding)


def _pdf_string(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def paragraphs_xml(paragraphs: list[str], *, padding: int = 0) -> bytes:
    body = "".join(f"<w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>" for text in paragraphs)
    return (f"<w:document {_W}><w:body>{body}" + " " * padding + "</w:body></w:document>").encode()


def content_types(
    *,
    main_parts: tuple[str, ...] = ("/word/document.xml",),
    extra: str = "",
) -> bytes:
    overrides = "".join(
        f'<Override PartName="{part}" ContentType="{DOCX_MAIN_TYPE}"/>' for part in main_parts
    )
    return (
        f'<?xml version="1.0"?><Types {_CONTENT_TYPES_NS}>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f"{overrides}{extra}</Types>"
    ).encode()


def relationships(extra: str = "") -> bytes:
    return (
        f'<?xml version="1.0"?><Relationships {_RELATIONSHIPS_NS}>'
        f'<Relationship Id="rId1" Type="{_OFFICE_DOCUMENT}" Target="word/document.xml"/>'
        f"{extra}</Relationships>"
    ).encode()


def docx(
    document: bytes | None = None,
    *,
    types: bytes | None = None,
    rels: bytes | None = None,
    extra: list[tuple[str, bytes]] | None = None,
    stored: list[tuple[str, bytes]] | None = None,
) -> bytes:
    """A DOCX package; ``extra`` entries are deflated and ``stored`` are not."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types() if types is None else types)
        archive.writestr("_rels/.rels", relationships() if rels is None else rels)
        archive.writestr(
            "word/document.xml",
            paragraphs_xml(["Pessoa Ficticia"]) if document is None else document,
        )
        for name, content in extra or []:
            archive.writestr(name, content)
        for name, content in stored or []:
            archive.writestr(name, content, compress_type=zipfile.ZIP_STORED)
    return out.getvalue()


def docx_of_size(size: int, paragraphs: list[str]) -> bytes:
    """A valid DOCX of exactly ``size`` bytes, padded by a stored entry."""
    document = paragraphs_xml(paragraphs)
    base = len(docx(document, stored=[("word/media/filler.bin", b"")]))
    return docx(document, stored=[("word/media/filler.bin", b"0" * (size - base))])
