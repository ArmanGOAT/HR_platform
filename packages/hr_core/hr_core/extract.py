"""Text extraction from resume files (PDF, DOCX). Needs the optional `extract` extra."""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass

logging.getLogger("pypdf").setLevel(logging.ERROR)  # keep warnings about broken files quiet
MIN_LETTERS = 30  # fewer letters in a PDF means a scan without a text layer
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ExtractError(Exception):
    """The file cannot be read (broken, encrypted, unsupported kind)."""


@dataclass
class Extracted:
    text: str
    pages: int | None
    has_text_layer: bool


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    return _CONTROL_RE.sub("", text)


def _letters(text: str) -> int:
    return sum(c.isalpha() for c in text)


def _extract_pdf(data: bytes) -> Extracted:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractError("encrypted pdf")
        parts = [page.extract_text() or "" for page in reader.pages]
        pages = len(reader.pages)
    except ExtractError:
        raise
    except Exception as exc:  # pypdf raises many different types on broken files
        raise ExtractError(f"cannot read pdf: {type(exc).__name__}") from exc
    text = _clean("\n\n".join(parts)).strip()
    return Extracted(text=text, pages=pages, has_text_layer=_letters(text) >= MIN_LETTERS)


def _extract_docx(data: bytes) -> Extracted:
    try:
        from docx import Document

        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                seen: set[int] = set()
                for cell in row.cells:
                    if id(cell._tc) in seen:  # merged cells repeat
                        continue
                    seen.add(id(cell._tc))
                    lines.extend(p.text for p in cell.paragraphs)
    except Exception as exc:
        raise ExtractError(f"cannot read docx: {type(exc).__name__}") from exc
    text = _clean("\n".join(lines)).strip()
    return Extracted(text=text, pages=None, has_text_layer=True)


def extract_text(data: bytes, kind: str) -> Extracted:
    """kind is one of "pdf", "docx", "png", "jpg"."""
    if kind == "pdf":
        return _extract_pdf(data)
    if kind == "docx":
        return _extract_docx(data)
    if kind in ("png", "jpg"):
        return Extracted(text="", pages=None, has_text_layer=False)  # OCR comes later
    raise ExtractError(f"unsupported kind: {kind}")
