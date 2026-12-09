"""Text extraction from resume files (PDF, DOCX). Needs the optional `extract` extra."""
from __future__ import annotations

import io
import logging
import re
import shutil
import time
from dataclasses import dataclass

logging.getLogger("pypdf").setLevel(logging.ERROR)  # keep warnings about broken files quiet
MIN_LETTERS = 30  # fewer letters in a PDF means a scan without a text layer
OCR_LANGS = "eng+rus"
OCR_DPI = 250
OCR_MAX_PAGES = 5
OCR_TIME_LIMIT = 25  # seconds for one resume (SLA: a scan < 30 s)
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ExtractError(Exception):
    """The file cannot be read (broken, encrypted, unsupported kind)."""


@dataclass
class Extracted:
    text: str
    pages: int | None
    has_text_layer: bool  # False: a scan that could not be read (no OCR available)
    ocr_used: bool = False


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


def ocr_available() -> bool:
    """True if pytesseract, Pillow and the tesseract binary are all present."""
    try:
        import pytesseract  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


def _ocr_images(images) -> str:
    """OCR of PIL images one by one; stops when the time limit is over and keeps what was read so far."""
    import pytesseract

    started = time.monotonic()
    parts = []
    for image in images:
        left = OCR_TIME_LIMIT - (time.monotonic() - started)
        if left <= 1:
            break
        try:
            parts.append(pytesseract.image_to_string(image, lang=OCR_LANGS, timeout=left))
        except RuntimeError:  # pytesseract raises RuntimeError when the timeout is hit
            break
    return _clean("\n\n".join(parts)).strip()


def _pdf_page_images(data: bytes):
    import pymupdf
    from PIL import Image

    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in list(doc)[:OCR_MAX_PAGES]:
            pix = page.get_pixmap(dpi=OCR_DPI, colorspace=pymupdf.csGRAY)
            yield Image.frombytes("L", (pix.width, pix.height), pix.samples)


def _ocr(data: bytes, kind: str, pages: int | None) -> Extracted:
    try:
        if kind == "pdf":
            text = _ocr_images(_pdf_page_images(data))
        else:
            from PIL import Image

            text = _ocr_images([Image.open(io.BytesIO(data))])
    except Exception as exc:  # broken pdf or image
        raise ExtractError(f"cannot read scan: {type(exc).__name__}") from exc
    return Extracted(text=text, pages=pages, has_text_layer=True, ocr_used=True)


def extract_text(data: bytes, kind: str) -> Extracted:
    """kind is one of "pdf", "docx", "png", "jpg". Scans are OCR-ed if tesseract is available."""
    if kind == "pdf":
        result = _extract_pdf(data)
        if not result.has_text_layer and ocr_available():
            return _ocr(data, kind, result.pages)
        return result
    if kind == "docx":
        return _extract_docx(data)
    if kind in ("png", "jpg"):
        if ocr_available():
            return _ocr(data, kind, None)
        return Extracted(text="", pages=None, has_text_layer=False)
    raise ExtractError(f"unsupported kind: {kind}")
