"""Split a resume into sections. The section names are a DB/API contract."""
from __future__ import annotations

import re
from dataclasses import dataclass

SECTIONS = ("summary", "experience", "project", "education", "skills", "other")
MAX_WORDS = 250
MAX_HEADER_WORDS = 5

_HEADERS: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary", "profile", "about me", "about", "objective", "professional summary",
        "career objective", "personal statement", "career summary", "professional profile",
        "о себе", "обо мне", "цель", "резюме",  # "резюме" is a title in Russian but harmless here
        "men haqimda", "maqsad",
    ),
    "experience": (
        "experience", "work experience", "employment", "work history", "professional experience",
        "employment history", "relevant experience", "professional background", "career history",
        "опыт работы", "опыт", "место работы", "ish tajribasi", "tajriba",
    ),
    "project": (
        "projects", "project", "personal projects", "academic projects", "key projects",
        "selected projects", "technical projects", "side projects", "pet projects",
        "проекты", "loyihalar",
    ),
    "education": (
        "education", "academic background", "education and training", "academic qualifications",
        "образование", "ta'lim", "talim", "ma'lumoti",
    ),
    "skills": (
        "skills", "technical skills", "technologies", "tech stack", "competencies", "key skills",
        "core skills", "core competencies", "skills and tools", "skills & tools",
        "tools and technologies", "technical expertise", "hard skills",
        "навыки", "ключевые навыки", "технические навыки", "ko'nikmalar", "texnologiyalar",
    ),
    "other": (
        "languages", "certificates", "certifications", "awards", "achievements", "interests",
        "hobbies", "courses", "volunteering", "references", "referees", "reference",
        "publications", "activities", "additional information", "personal information",
        "personal details", "contact", "contacts", "contact information", "licenses",
        "языки", "сертификаты", "достижения", "интересы", "хобби", "курсы", "рекомендации",
        "контакты", "til bilimi", "tillar", "sertifikatlar", "yutuqlar", "qiziqishlar",
        "tavsiyalar",
    ),
}
_HEADER_MAP = {phrase: section for section, phrases in _HEADERS.items() for phrase in phrases}
_APOSTROPHES = re.compile(r"[ʻʼ’‘`´]")
_EDGE_RE = re.compile(r"^[\W_]+|[\W_]+$")


@dataclass
class Chunk:
    section: str
    text: str


def match_header(line: str) -> str | None:
    """Return the section name if the line is a known header, else None."""
    if len(line) > 60:
        return None
    key = _EDGE_RE.sub("", _APOSTROPHES.sub("'", line.casefold()))
    key = re.sub(r"\s+", " ", key)
    if not key or len(key.split()) > MAX_HEADER_WORDS:
        return None
    return _HEADER_MAP.get(key)


def _split_long(text: str) -> list[str]:
    """Cut a section over MAX_WORDS at line boundaries (blank lines are kept as lines)."""
    pieces: list[str] = []
    current: list[str] = []
    size = 0
    for line in text.split("\n"):
        n = len(line.split())
        if current and size + n > MAX_WORDS:
            pieces.append("\n".join(current).strip())
            current, size = [], 0
        current.append(line)
        size += n
    pieces.append("\n".join(current).strip())
    return [p for p in pieces if p]


def split_sections(text: str) -> list[Chunk]:
    blocks: list[tuple[str, list[str]]] = [("summary", [])]  # text before any header
    for line in text.split("\n"):
        section = match_header(line.strip())
        if section is not None:
            blocks.append((section, []))
        else:
            blocks[-1][1].append(line)
    chunks: list[Chunk] = []
    for section, lines in blocks:
        body = "\n".join(lines).strip()
        if not body:
            continue
        chunks.extend(Chunk(section, piece) for piece in _split_long(body))
    return chunks
