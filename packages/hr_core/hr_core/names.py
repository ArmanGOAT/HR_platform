"""Find a person's name in the first lines of a resume and replace it everywhere."""
from __future__ import annotations

import re

from .chunking import match_header

NAME = "[NAME]"
# Resume words that are never names (a title line like "Python Developer" is not a person).
STOP_WORDS = frozenset("""
resume cv curriculum vitae developer engineer frontend backend fullstack full stack junior middle
senior lead software web mobile data scientist analyst manager designer intern summary profile
contact contacts education experience skills tashkent uzbekistan samarkand city country phone
email mail address name surname position objective about me personal information details career
professional work employment history projects project technical technologies languages
machine learning deep artificial intelligence science engineering product business system devops
cloud security quality assurance qa ui ux graphic java python javascript typescript react angular
node sql php golang kotlin swift android ios flutter testing tester administrator consultant
specialist architect programmer freelance remote experienced motivated passionate driven seeking
university institute college school academy state international company group llc inc ltd
student bachelor master degree
резюме разработчик инженер программист менеджер аналитик дизайнер стажер тестировщик специалист
опыт образование навыки контакты проекты профиль цель ташкент узбекистан телефон почта адрес
dasturchi muhandis tajriba toshkent universiteti
""".split())
GENERIC_EMAIL_WORDS = frozenset("info mail admin contact career jobs work support resume dev office hello".split())
PATRONYMICS = frozenset({"o'g'li", "ogli", "ugli", "qizi", "kizi", "оглы", "кызы", "угли"})
# a word: letters, with ' or - inside
WORD_RE = re.compile(r"^[^\W\d_](?:[^\W\d_]|['\-])*$")
# separators between a name and a job title: | — – • , : ; and a spaced hyphen
SPLIT_RE = re.compile(r"\s*[|—–•·,:;]\s*|\s+-\s+")
FIRST_LINES = 6
# four or more single letters separated by spaces
SPACED_RE = re.compile(r"^(?:[^\W\d_]\s+){3,}[^\W\d_]$")


def is_stop(word: str) -> bool:
    return any(part in STOP_WORDS for part in word.lower().split("-"))


def name_words(segment: str) -> list[str] | None:
    """The words of the segment if it looks like a name: 2-4 capitalized words."""
    words = segment.strip().split()
    while words and words[-1].lower() in PATRONYMICS:
        words.pop()
    if not 2 <= len(words) <= 4 or match_header(segment.strip()):
        return None
    ok = all(WORD_RE.match(w) and w[0].isupper() and not is_stop(w) for w in words)
    return words if ok else None


def first_lines(text: str, n: int = FIRST_LINES) -> list[str]:
    return [line.strip() for line in text.split("\n") if line.strip()][:n]


def is_name_word(word: str) -> bool:
    return bool(WORD_RE.match(word)) and word[0].isupper() and not is_stop(word)


def leading_words(segment: str) -> list[str] | None:
    """2-3 capitalized non-stop words at the start, followed by more text (a title, a sentence)."""
    words = segment.split()
    run = 0
    while run < len(words) and is_name_word(words[run]):
        run += 1
    return words[:run] if 2 <= run <= 3 and len(words) > run else None


def one_word_lines(lines: list[str]) -> list[str] | None:
    """JOHN / SMITH on two lines is a name; one name-like word on the first line is a first name."""
    singles = [line for line in lines[:2] if len(line.split()) == 1 and is_name_word(line)]
    if len(singles) == 2:
        return singles
    return singles[:1] if lines and lines[0] in singles else None


def find_name(text: str) -> list[str] | None:
    lines = first_lines(text)
    for line in lines:
        for segment in SPLIT_RE.split(line):
            words = name_words(segment)
            if words:
                return words
    for line in lines[:3]:
        for segment in SPLIT_RE.split(line):
            words = leading_words(segment)
            if words:
                return words
    return one_word_lines(lines)


def mask_spaced_name(text: str) -> tuple[str, list[str]]:
    """A line like "J O H N  S M I T H" (4+ single letters) becomes [NAME]; return its words."""
    lines = text.split("\n")
    seen = 0
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        seen += 1
        if seen > FIRST_LINES:
            break
        if SPACED_RE.match(line.strip()):
            parts = ["".join(g.split()) for g in re.split(r"\s{2,}", line.strip())]
            if not any(is_stop(p) or match_header(p) for p in parts):
                lines[i] = NAME
                return "\n".join(lines), parts
    return text, []


def email_words(raw_emails: list[str]) -> list[str]:
    """Name-like parts of e-mail local parts: john.smith@ -> john, smith."""
    out = []
    for email in raw_emails[:3]:
        for part in re.split(r"[._\-+\d]+", email.split("@")[0]):
            if len(part) >= 3 and part.isalpha() and part.lower() not in GENERIC_EMAIL_WORDS \
                    and not is_stop(part):
                out.append(part)
    return out


def replace_names(text: str, words: list[str]) -> str:
    """Replace Title-case and ALL-CAPS forms of each word (3+ letters), whole words only."""
    forms = set()
    for word in words:
        for part in [word, *word.split("-")]:
            if len(part) >= 3:
                forms |= {part.capitalize(), part.upper()}
    if not forms:
        return text
    alt = "|".join(re.escape(f) for f in sorted(forms, key=len, reverse=True))
    text = re.sub(rf"(?<!\w)(?:{alt})(?!\w)", NAME, text)  # case-sensitive on purpose
    patronymic = "|".join(re.escape(p) for p in PATRONYMICS)
    text = re.sub(rf"(?<=\[NAME\])[ \t]+(?:{patronymic})(?!\w)", "", text, flags=re.I)
    return re.sub(r"\[NAME\](?:[ \t]+\[NAME\])+", NAME, text)  # one name -> one tag
