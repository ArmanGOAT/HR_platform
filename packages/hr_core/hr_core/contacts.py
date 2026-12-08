"""Patterns and replacement of contacts: e-mails, links, @usernames, phones."""
from __future__ import annotations

import re
from collections import Counter

EMAIL, PHONE, LINK, CONTACT = "[EMAIL]", "[PHONE]", "[LINK]", "[CONTACT]"

TRAIL = r"""[^\s<>]*[^\s<>.,;:!?)\]}"'»]"""  # URL body without trailing punctuation
# e-mail address
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
# t.me / telegram.me / tg:// links
TME_RE = re.compile(rf"(?<![\w.])(?:(?:https?://)?(?:www\.)?(?:t|telegram)\.me/|tg://){TRAIL}", re.I)
# http(s):// and www. links
URL_RE = re.compile(rf"(?<![\w.])(?:https?://|www\.){TRAIL}", re.I)
# social sites written without http, e.g. linkedin.com/in/name
SOCIAL_RE = re.compile(
    r"(?<![\w.@])(?:linkedin|github|gitlab|behance|facebook|instagram|twitter|kaggle|medium)"
    rf"\.(?:com|io)/{TRAIL}", re.I)
# @username (not @Override or @angular/core)
USER_RE = re.compile(r"(?<![\w@])@(?!override\b|autowired\b|component\b)[A-Za-z0-9_]{4,32}(?![\w@/])", re.I)

# Uzbek number with country code: +998 90 123 45 67
UZ_FULL_RE = re.compile(r"(?<!\w)\+?998[ \-]?\(?\d{2}\)?[ \-]?\d{3}[ \-]?\d{2}[ \-]?\d{2}(?!\d)")
# international number: a leading + is required
INTL_RE = re.compile(
    r"(?<![\w+])\+\d{1,3}(?:[ \-]?\(\d{2,4}\)|[ \-]?\d{2,4})(?:[ \-]?\d{2,4}){1,4}(?!\d)")
# local Uzbek number 90 123-45-67 (2-3-2-2 keeps salaries like "1 500 000" safe)
UZ_LOCAL_RE = re.compile(r"(?<![\w+\-])\(?\d{2}\)?[ \-]?\d{3}[ \-]\d{2}[ \-]\d{2}(?![\d\-]?\d)")
# bare 9-digit Uzbek mobile number
UZ_BARE_RE = re.compile(r"(?<!\w)(?:20|33|50|55|70|71|77|78|88|9\d)\d{7}(?!\w)")
# safety net: 998 + 9 digits with any separators
SAFETY_PHONE_RE = re.compile(r"\+?998(?:[ \-()]*\d){9}(?!\d)")

PHONE_RES = [UZ_FULL_RE, INTL_RE, UZ_LOCAL_RE, UZ_BARE_RE]


def _ok(pattern: re.Pattern[str], s: str) -> bool:
    return pattern is not INTL_RE or 9 <= sum(c.isdigit() for c in s) <= 15


def _sub(pattern: re.Pattern[str], repl: str, text: str, counts: Counter, key: str) -> str:
    def fn(m: re.Match[str]) -> str:
        if not _ok(pattern, m.group(0)):
            return m.group(0)
        counts[key] += 1
        return repl
    return pattern.sub(fn, text)


def mask_contacts(text: str, counts: Counter) -> str:
    text = _sub(EMAIL_RE, EMAIL, text, counts, "email")
    text = _sub(TME_RE, CONTACT, text, counts, "contact")
    text = _sub(URL_RE, LINK, text, counts, "link")
    text = _sub(SOCIAL_RE, LINK, text, counts, "link")
    text = _sub(USER_RE, CONTACT, text, counts, "contact")
    for pattern in PHONE_RES:
        text = _sub(pattern, PHONE, text, counts, "phone")
    return text


def safety_pass(text: str, counts: Counter) -> str:
    text = _sub(EMAIL_RE, EMAIL, text, counts, "email")
    return _sub(SAFETY_PHONE_RE, PHONE, text, counts, "phone")


def normalize_phone(raw: str) -> str:
    digits = "".join(c for c in raw if c.isdigit())
    return "998" + digits if len(digits) == 9 else digits  # local Uzbek -> 998...


def first_contact(raw: str) -> str | None:
    """The first e-mail (lowercase) or else the first phone (digits), as a string."""
    m = EMAIL_RE.search(raw)
    if m:
        return "email:" + m.group(0).lower()
    for link in (TME_RE, URL_RE, SOCIAL_RE):  # digits inside links are not phones
        raw = link.sub(" ", raw)
    hits = [m for p in PHONE_RES for m in p.finditer(raw) if _ok(p, m.group(0))]
    if not hits:
        return None
    return "phone:" + normalize_phone(min(hits, key=lambda m: m.start()).group(0))
