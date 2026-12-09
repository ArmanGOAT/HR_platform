"""The one call used by the ingest worker and the offline scripts."""
from __future__ import annotations

from dataclasses import dataclass, field

from .anonymize import anonymize, person_key
from .chunking import Chunk, split_sections
from .extract import ExtractError, extract_text
from .language import detect_language
from .skills import SkillIndex, extract_skills


@dataclass
class Processed:
    status: str  # "ready" or "failed"
    error: str | None = None  # needs_ocr, empty_text, broken_file
    language: str = "unknown"
    supported: bool = False  # only English is searchable for now
    ocr_used: bool = False
    pages: int | None = None
    person_key: str | None = None
    text: str = ""  # anonymized
    chunks: list[Chunk] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    name_found: bool = False
    counts: dict[str, int] = field(default_factory=dict)


def process_resume(data: bytes, kind: str, secret: str, skills: SkillIndex) -> Processed:
    try:
        extracted = extract_text(data, kind)
    except ExtractError:
        return Processed(status="failed", error="broken_file")
    if not extracted.has_text_layer:
        return Processed(status="failed", error="needs_ocr", pages=extracted.pages)
    if not extracted.text.strip():
        return Processed(status="failed", error="empty_text", pages=extracted.pages)

    key = person_key(extracted.text, secret)  # on the raw text, before anonymization
    anon = anonymize(extracted.text)
    language = detect_language(anon.text)
    return Processed(
        status="ready", language=language, supported=language == "en", pages=extracted.pages,
        ocr_used=extracted.ocr_used, person_key=key, text=anon.text, chunks=split_sections(anon.text),
        skills=extract_skills(anon.text, skills), name_found=anon.name_found, counts=anon.counts,
    )
