"""Step 2a of the market radar: rules that read one vacancy text.

Skills come from hr_core (dictionary in configs/skills.json, works in any language).
Level, work format and the keyword baseline for the role are plain regular expressions.
The role model itself (TF-IDF + logistic regression, small neural net) lives in role_models.py.
"""
from __future__ import annotations

import re
from pathlib import Path

from hr_core.language import detect_language
from hr_core.skills import extract_skills, load_skills

ROOT = Path(__file__).resolve().parents[2]
SKILLS = load_skills(ROOT / "configs" / "skills.json")

ROLES = ["Backend", "Frontend", "Fullstack", "Mobile", "Data/ML", "DevOps", "QA", "Design", "PM/BA", "Other"]

# ---------- free labels: direction hashtags of @uzdev_jobs ----------
# Only hashtags that name a profession. Stack hashtags (#php, #python, #java) are skills, not roles:
# a PHP post can be backend or fullstack, so we do not use them as labels.
HASHTAG_ROLE = {
    "Backend": ["backend", "бэкенд", "бекенд"],
    "Frontend": ["frontend", "фронтенд"],
    "Fullstack": ["fullstack", "фулстек"],
    "Mobile": ["mobile", "android", "ios", "flutter", "reactnative"],
    "Data/ML": ["data", "dataengineer", "datascience", "datascientist", "ml", "ai", "dataanalyst", "bi"],
    "DevOps": ["devops", "сисадмин", "админ", "системный_админ", "sysadmin", "sre"],
    "QA": ["qa", "тестировщик", "tester"],
    "Design": ["дизайнер", "designer", "ux", "ui", "design"],
    "PM/BA": ["pm", "аналитик", "ba", "productmanager", "projectmanager", "scrum"],
    "Other": ["преподаватель", "smm", "sales", "hr", "support", "seo", "копирайтер", "менеджер", "mentor", "ментор"],
}
_TAG_TO_ROLE = {t: role for role, tags in HASHTAG_ROLE.items() for t in tags}


def hashtag_role(hashtags: list[str]) -> str | None:
    """The role if the post's direction hashtags name exactly one role, else None."""
    roles = {_TAG_TO_ROLE[h.lstrip("#").lower()] for h in hashtags if h.lstrip("#").lower() in _TAG_TO_ROLE}
    return roles.pop() if len(roles) == 1 else None


_HASHTAG = re.compile(r"#\w+")
_PLACEHOLDER = re.compile(r"\[(?:EMAIL|PHONE|CONTACT|LINK)\]")


def text_without_hashtags(text: str) -> str:
    """What the role models see: hashtags are the labels, so they must not be in the input."""
    return re.sub(r"\s+", " ", _PLACEHOLDER.sub(" ", _HASHTAG.sub(" ", text))).strip()


# ---------- role: keyword dictionary (experiment a) ----------
ROLE_KEYWORDS = {
    "Backend": r"backend|back-end|бэкенд|бекенд|php|laravel|django|flask|fastapi|spring|node\.?js|golang|\.net|asp\.net|ruby|rails|yii|symfony|microservice|микросервис",
    "Frontend": r"frontend|front-end|фронтенд|react|vue|angular|html|css|верстк|next\.js|svelte|jquery|вёрстк|veb ?dizayn",
    "Fullstack": r"full[- ]?stack|фулл?[- ]?стек",
    "Mobile": r"android|\bios\b|flutter|react native|swift|kotlin|мобильн|mobile|xcode|mobil",
    "Data/ML": r"data scien|data engineer|data analy|machine learning|\bml\b|\bai\b|нейро|pandas|spark|\betl\b|big data|power bi|tableau|\bnlp\b|computer vision|аналитик данных|ma'lumotlar tahlil",
    "DevOps": r"devops|\bsre\b|kubernetes|docker|ci/cd|jenkins|terraform|ansible|sysadmin|сисадмин|системн\w+ администратор|системный админ|инфраструктур|сетев\w+ инженер|tizim administrator",
    "QA": r"\bqa\b|тестировщик|тестировани|\btester\b|quality assurance|selenium|автотест|test engineer|testlovchi|sinov",
    "Design": r"дизайнер|designer|figma|ui/ux|\bux\b|\bui\b|photoshop|illustrator|motion|graphic|dizayner|grafik|3d",
    "PM/BA": r"project manager|product manager|product owner|scrum|business analyst|бизнес-аналитик|системный аналитик|менеджер проект|менеджер по продукт|аналитик|\bpm\b|\bba\b|loyiha menejer|jira",
}
_ROLE_RE = {r: re.compile(p, re.IGNORECASE) for r, p in ROLE_KEYWORDS.items()}


def keyword_role(text: str) -> str:
    """Role with the most distinct keyword hits; no hits -> Other. Ties go to the first role in ROLES."""
    scores = {r: len(set(m.group(0).lower() for m in rx.finditer(text))) for r, rx in _ROLE_RE.items()}
    best = max(ROLES[:-1], key=lambda r: (scores[r], -ROLES.index(r)))
    return best if scores[best] > 0 else "Other"


# ---------- level and format ----------
_LEVELS = [
    ("intern", r"\bintern(?:ship)?s?\b|стаж[её]р|стажировк|amaliyot|trainee"),
    ("junior", r"\bjunior\b|\bjr\b|джун|младш|junior\+|\bjunyor\b"),
    ("middle", r"\bmiddle\b|\bmid\b|миддл|мидл|\bintermediate\b"),
    ("senior", r"\bsenior\b|\bsr\b|сеньор|синьор|старший"),
    ("lead", r"team\s?lead|tech\s?lead|тимлид|тим\s?лид|\blead\s+(?:developer|engineer|designer|qa)|head of|\bcto\b"),
]
_LEVEL_RE = [(name, re.compile(p, re.IGNORECASE)) for name, p in _LEVELS]


def parse_level(text: str) -> str | None:
    """The level named first in the text (hashtags included); None if no level is named."""
    hits = [(m.start(), name) for name, rx in _LEVEL_RE if (m := rx.search(text))]
    return min(hits)[1] if hits else None


_REMOTE = re.compile(r"\bremote\b|удал[её]н|дистанц|masofaviy|masofadan|#remote", re.IGNORECASE)
_OFFICE = re.compile(r"\boffice\b|офис|\bofis", re.IGNORECASE)
_HYBRID = re.compile(r"hybrid|гибрид|gibrid", re.IGNORECASE)


def parse_format(text: str) -> str | None:
    if _HYBRID.search(text):
        return "hybrid"
    remote, office = bool(_REMOTE.search(text)), bool(_OFFICE.search(text))
    if remote and office:
        return "hybrid"        # "remote or office" means the employer allows both
    return "remote" if remote else "office" if office else None


def parse_rules(text: str, hashtags: list[str]) -> dict:
    """Everything except the role: skills, level, format, language."""
    return {
        "skills": extract_skills(text, SKILLS),
        "level": parse_level(text),
        "work_format": parse_format(text),
        "language": detect_language(text_without_hashtags(text)),
    }
