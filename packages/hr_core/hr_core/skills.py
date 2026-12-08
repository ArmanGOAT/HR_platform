"""Skill dictionary: load configs/skills.json and find skills in text."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

# Terms that are also ordinary words or abbreviations: matched case-sensitively, as written.
STRICT_TERMS = frozenset({
    "Go", "Swift", "Dart", "Rust", "Ruby", "Java", "Spark", "Excel", "Unity",
    "ML", "JS", "TS", "UI", "UX", "REST", "Node", "Nest", "Vue", "Kafka", "Mongo", "Rails", "Shell",
})
# One-letter languages: only inside a list ("Python, R, SQL" or "C/C++").
SINGLE_LETTER = frozenset({"C", "R"})

_LIST_LEFT = ",/|;•·(:"
_LIST_RIGHT = ",/|;•·)"
# before a strict term: blocks it when glued to a word char, +, #, a dot or a hyphen
_STRICT_PRE = r"(?<![\w+#.\-])"
# after a strict term: blocks word chars, + or #, a hyphen plus letter (Go-to-market) and 's
_STRICT_POST = r"(?![\w+#]|-[A-Za-z]|'[a-z])"
# before a normal term: blocks only a letter, digit or underscore (middle of a word)
_LOOSE_PRE = r"(?<![A-Za-z0-9_])"
# after a normal term: blocks only a letter, digit or underscore, so punctuation is fine
_LOOSE_POST = r"(?![A-Za-z0-9_])"
# a lone capital C or R, blocked when glued to letters, +, #, & (R&D), dot or hyphen
_SINGLE_RE = re.compile(r"(?<![\w+#&'.\-])([CR])(?![\w+#&'.\-])")


@dataclass
class SkillIndex:
    loose: re.Pattern[str] | None  # case-insensitive terms
    strict: re.Pattern[str] | None  # case-sensitive terms
    canon: dict[str, str]  # lowercase term (loose) or exact term (strict) -> canonical
    single: dict[str, str]  # "C"/"R" -> canonical
    names: list[str]


def _term_regex(term: str) -> str:
    return re.escape(term).replace(r"\ ", r"[ \t]+")


def _compile(terms: list[str], pre: str, post: str, flags: int) -> re.Pattern[str] | None:
    if not terms:
        return None
    alt = "|".join(_term_regex(t) for t in sorted(terms, key=len, reverse=True))
    return re.compile(f"{pre}(?:{alt}){post}", flags)


def build_index(data: dict[str, list[str]]) -> SkillIndex:
    loose_terms: dict[str, str] = {}
    strict_terms: dict[str, str] = {}
    single: dict[str, str] = {}
    for canonical, synonyms in data.items():
        for term in [canonical, *synonyms]:
            if term in SINGLE_LETTER:
                single.setdefault(term, canonical)
            elif term in STRICT_TERMS:
                strict_terms.setdefault(term, canonical)
            else:
                loose_terms.setdefault(re.sub(r"\s+", " ", term.lower()), canonical)
    return SkillIndex(
        loose=_compile(list(loose_terms), _LOOSE_PRE, _LOOSE_POST, re.IGNORECASE),
        strict=_compile(list(strict_terms), _STRICT_PRE, _STRICT_POST, 0),
        canon={**loose_terms, **strict_terms},
        single=single,
        names=list(data),
    )


def load_skills(path: str | Path) -> SkillIndex:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
            isinstance(v, list) and all(isinstance(s, str) for s in v) for v in data.values()):
        raise ValueError("skills file must be {canonical: [synonym, ...]}")
    return build_index(data)


def _in_list(text: str, start: int, end: int) -> bool:
    """True if a list separator touches the match (spaces allowed)."""
    i = start
    while i > 0 and text[i - 1] in " \t":
        i -= 1
    left_ok = i == 0 or text[i - 1] in _LIST_LEFT or text[i - 1] == "\n"
    j = end
    while j < len(text) and text[j] in " \t":
        j += 1
    right_ok = j < len(text) and text[j] in _LIST_RIGHT
    return left_ok or right_ok


def extract_skills(text: str, index: SkillIndex) -> list[str]:
    """Canonical skill names, unique, in order of first appearance."""
    found: list[tuple[int, str]] = []
    if index.loose:
        found += [(m.start(), index.canon[re.sub(r"\s+", " ", m.group(0).lower())])
                  for m in index.loose.finditer(text)]
    if index.strict:
        found += [(m.start(), index.canon[re.sub(r"\s+", " ", m.group(0))])
                  for m in index.strict.finditer(text)]
    for m in _SINGLE_RE.finditer(text):
        canonical = index.single.get(m.group(1))
        if canonical and _in_list(text, m.start(), m.end()):
            found.append((m.start(), canonical))
    result: list[str] = []
    for _, name in sorted(found):
        if name not in result:
            result.append(name)
    return result
