"""Language detection for resumes: en / ru / uz / unknown. Word lists, no models."""
from __future__ import annotations

import re

MIN_LETTERS = 50
UZ_CYRILLIC = set("ўқғҳЎҚҒҲ")
_PLACEHOLDER_RE = re.compile(r"\[[A-Z]+\]")
_WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)*")
_UZ_APOSTROPHE_RE = re.compile(r"\b\w*[og]'[a-z]\w*")

EN_WORDS = frozenset("""
the and of to in for with on at by as is was were are be been have has had will that this
from or an a it its their our my experience skills education work worked working
responsible developed development developer engineer software team project projects
university using used built building management years year company summary languages
language profile objective designed implemented led managed created collaborated
include including strong knowledge proficient bachelor master degree certificate
""".split())

UZ_WORDS = frozenset("""
va bilan yil yili yillar ish ishlash ishlagan tajriba tajribasi loyiha loyihalar
dasturchi universiteti universitet ma'lumot ma'lumotlar uchun haqida bo'yicha
tili tillar ingliz ingliz-tili rus o'zbek fakulteti kurs mutaxassis ko'nikmalar
ko'nikma bilim malaka shahar tug'ilgan manzil ta'lim kompaniya kompaniyasi
lavozim lavozimi mas'ul rivojlantirish yaratish ishladim oldim bo'lgan
""".split())


def _letter_counts(text: str) -> tuple[int, int, int]:
    """Return (latin, cyrillic, uzbek-cyrillic) letter counts."""
    latin = cyr = uz = 0
    for ch in text:
        if not ch.isalpha():
            continue
        if "a" <= ch.lower() <= "z":
            latin += 1
        elif "Ѐ" <= ch <= "ӿ":
            cyr += 1
            uz += ch in UZ_CYRILLIC
    return latin, cyr, uz


def detect_language(text: str) -> str:
    text = _PLACEHOLDER_RE.sub(" ", text)
    latin, cyr, uz_letters = _letter_counts(text)
    if latin + cyr < MIN_LETTERS:
        return "unknown"
    if cyr > latin:  # the majority script decides for mixed resumes
        return "uz" if uz_letters >= 2 else "ru"
    lowered = text.lower()
    for apostrophe in ("ʻ", "ʼ", "’", "‘", "`", "´"):
        lowered = lowered.replace(apostrophe, "'")
    words = _WORD_RE.findall(lowered)
    en_hits = sum(w in EN_WORDS for w in words)
    uz_hits = sum(w in UZ_WORDS for w in words) + len(_UZ_APOSTROPHE_RE.findall(lowered))
    if en_hits >= 3 and en_hits >= 2 * uz_hits:
        return "en"
    if uz_hits >= 3 and uz_hits >= 2 * en_hits:
        return "uz"
    return "unknown"
