"""Remove personal data from resume text and compute the keyed person_key.

Order: e-mails, links, @usernames, phones, attributes and address, references, names,
then a final safety pass for e-mails and phones.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from collections import Counter
from dataclasses import dataclass

from .chunking import match_header
from .contacts import EMAIL_RE, first_contact, mask_contacts, safety_pass
from .names import NAME, email_words, find_name, mask_spaced_name, replace_names

ADDRESS, REMOVED = "[ADDRESS]", "[REMOVED]"

LABELS = (
    r"date of birth|birth date|dob|born|age|gender|sex|marital status|nationality|citizenship"
    r"|religion|дата рождения|возраст|пол|семейное положение|национальность|гражданство"
    r"|tug'ilgan sana|yoshi|jinsi|oilaviy holati|millati"
)
# "Label: value" up to the end of the line or a | • ; separator
ATTR_RE = re.compile(rf"(?<!\w)({LABELS})([ \t]*:[ \t]*)([^\n|•;]+)", re.I)
# a line starting with Address / Адрес / Manzil and a value
ADDR_RE = re.compile(r"^([ \t•\-*]*(?:address|адрес|manzil)[ \t]*[:\-–—][ \t]*)\S.*$", re.I | re.M)
# a References header line (also with text after the colon)
REF_RE = re.compile(r"^\W*(?:references?|referees?|рекомендации|tavsiyalar)\W*(?::.*)?$", re.I)
APOSTROPHE_RE = re.compile(r"[ʻʼ’‘`]")  # unify O'g'li / Oʻgʻli


@dataclass
class Anonymized:
    text: str
    counts: dict[str, int]
    name_found: bool


def person_key(text: str, secret: str) -> str | None:
    """HMAC-SHA256 of the first e-mail or phone. Call it on the RAW text."""
    if not secret:
        raise ValueError("secret must not be empty")
    contact = first_contact(text)
    if contact is None:
        return None
    return hmac.new(secret.encode(), contact.encode(), hashlib.sha256).hexdigest()


def remove_attributes(text: str, counts: Counter) -> str:
    def attr(m: re.Match[str]) -> str:
        counts["removed"] += 1
        return f"{m.group(1)}{m.group(2)}{REMOVED}"

    def addr(m: re.Match[str]) -> str:
        counts["address"] += 1
        return m.group(1) + ADDRESS
    return ADDR_RE.sub(addr, ATTR_RE.sub(attr, text))


def drop_references(text: str, counts: Counter) -> str:
    """Keep the References header, replace its content up to the next known header."""
    out: list[str] = []
    skipping = False
    for line in text.split("\n"):
        if REF_RE.match(line.strip()):
            out += [line.split(":")[0], REMOVED]
            counts["removed"] += 1
            skipping = True
        elif skipping and match_header(line.strip()):
            skipping = False
            out.append(line)
        elif not skipping:
            out.append(line)
    return "\n".join(out)


def anonymize(text: str) -> Anonymized:
    counts: Counter = Counter()
    emails = EMAIL_RE.findall(text)
    text = APOSTROPHE_RE.sub("'", text)
    text = mask_contacts(text, counts)
    text = remove_attributes(text, counts)
    text = drop_references(text, counts)

    base = text.count(NAME)
    text, spaced = mask_spaced_name(text)
    header = find_name(text) or []
    words = header + spaced + email_words(emails)  # the e-mail is extra evidence
    if words:
        text = replace_names(text, words)
    counts["name"] = text.count(NAME) - base
    text = safety_pass(text, counts)
    found = bool(header or spaced) or counts["name"] > 0
    return Anonymized(text=text, counts={k: v for k, v in counts.items() if v}, name_found=found)
