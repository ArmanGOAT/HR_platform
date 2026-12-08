"""Strip recruiter contacts from vacancy text. Pure functions, no Telethon."""
from __future__ import annotations

import re
from collections import Counter

EMAIL, CONTACT, LINK, PHONE = "[EMAIL]", "[CONTACT]", "[LINK]", "[PHONE]"
# Names of the keys in the returned counts dict.
HIDDEN, K_EMAIL, K_TME, K_LINK, K_USER, K_PHONE = (
    "hidden_contact", "email", "tg_link", "link", "username", "phone")

TRAIL = r"""[^\s<>]*[^\s<>.,;:!?)\]}"'»]"""  # URL body, no trailing punctuation

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
TME_RE = re.compile(
    rf"(?<![\w.])(?:(?:https?://)?(?:www\.)?(?:t|telegram)\.me/{TRAIL}|tg://{TRAIL})",
    re.IGNORECASE)
URL_RE = re.compile(rf"(?<![\w.])(?:https?://|www\.){TRAIL}", re.IGNORECASE)
USER_RE = re.compile(r"(?<![\w@])@[A-Za-z0-9_]{4,32}(?![A-Za-z0-9_@])")

# Uzbek numbers: +998 90 123 45 67, 998901234567, +998 (90) 123-45-67
UZ_FULL_RE = re.compile(
    r"(?<!\w)\+?998[ \-]?\(?\d{2}\)?[ \-]?\d{3}[ \-]?\d{2}[ \-]?\d{2}(?!\d)")
# Local numbers: 90 123-45-67, (90) 123 45 67. The 2-3-2-2 grouping with
# separators is what keeps salaries like "1 500 000" or "10 000 000" safe.
UZ_LOCAL_RE = re.compile(
    r"(?<![\w+\-])\(?\d{2}\)?[ \-]?\d{3}[ \-]\d{2}[ \-]\d{2}(?![\d\-]?\d)")
# Bare 9-digit mobile numbers: operator/area code 20, 33, 50, 55, 70, 71, 77, 78, 88, 90-99.
UZ_BARE_RE = re.compile(r"(?<!\w)(?:20|33|50|55|70|71|77|78|88|9\d)\d{7}(?!\w)")
# Other international numbers: a leading "+" is required.
INTL_RE = re.compile(
    r"(?<![\w+])\+\d{1,3}(?:[ \-]?\(\d{2,4}\)|[ \-]?\d{2,4})(?:[ \-]?\d{2,4}){1,4}(?!\d)")

# Unanchored patterns for the final safety pass.
SAFETY_PHONE_RE = re.compile(r"\+?998\d{9}(?!\d)")


def _sub(pattern: re.Pattern[str], repl: str, text: str, counts: Counter, key: str,
         accept=None) -> str:
    def fn(m: re.Match[str]) -> str:
        if accept and not accept(m.group(0)):
            return m.group(0)
        counts[key] += 1
        return repl
    return pattern.sub(fn, text)


def _digits_ok(s: str) -> bool:
    return 9 <= sum(c.isdigit() for c in s) <= 15


def replace_spans(text: str, spans: list[tuple[int, int]]) -> tuple[str, int]:
    """Replace (offset, length) spans, given in UTF-16 code units, with [CONTACT]."""
    if not spans:
        return text, 0
    units = text.encode("utf-16-le")
    n_units = len(units) // 2
    out: list[bytes] = []
    pos = count = 0
    for off, length in sorted(spans):
        end = min(off + length, n_units)
        if length <= 0 or off < pos or off >= n_units:  # empty, overlapping or out of range
            continue
        out.append(units[2 * pos:2 * off])
        out.append(CONTACT.encode("utf-16-le"))
        pos = end
        count += 1
    out.append(units[2 * pos:])
    return b"".join(out).decode("utf-16-le", errors="replace"), count


def _regex_pass(text: str, counts: Counter) -> str:
    text = _sub(EMAIL_RE, EMAIL, text, counts, K_EMAIL)
    text = _sub(TME_RE, CONTACT, text, counts, K_TME)
    text = _sub(URL_RE, LINK, text, counts, K_LINK)
    text = _sub(USER_RE, CONTACT, text, counts, K_USER)
    text = _sub(UZ_FULL_RE, PHONE, text, counts, K_PHONE)
    text = _sub(INTL_RE, PHONE, text, counts, K_PHONE, _digits_ok)
    text = _sub(UZ_LOCAL_RE, PHONE, text, counts, K_PHONE)
    text = _sub(UZ_BARE_RE, PHONE, text, counts, K_PHONE)
    return text


def clean_text(text: str, spans: list[tuple[int, int]] | None = None) -> tuple[str, dict[str, int]]:
    """Return (clean_text, counts of replacements per contact type)."""
    counts: Counter = Counter()
    text, hidden = replace_spans(text, spans or [])
    if hidden:
        counts[HIDDEN] = hidden
    text = _regex_pass(text, counts)
    # Final safety check: looser patterns without word boundaries.
    text = _sub(EMAIL_RE, EMAIL, text, counts, K_EMAIL)
    text = _sub(SAFETY_PHONE_RE, PHONE, text, counts, K_PHONE)
    return text, dict(counts)
