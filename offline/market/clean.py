"""Step 1 of the market radar: raw Telegram posts -> clean vacancies.

Drops posts that are not vacancies, too short posts, exact duplicates and reposts.
Writes data/market/clean/vacancies.jsonl (git-ignored) and prints the count after every step.
Never prints post text.

    python offline/market/clean.py
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "market" / "raw"
OUT = ROOT / "data" / "market" / "clean" / "vacancies.jsonl"

MIN_CHARS = 100          # shorter than this (without hashtags and contacts) is not a vacancy text
NEAR_DUP_JACCARD = 0.8   # DESIGN_DOC: 5-word shingles, same channel
SHINGLE = 5

# itmarket_uz mixes vacancies and resumes; the channel tags them, so we trust its tags.
VACANCY_TAGS = {"#vacancy", "#вакансия", "#vakansiya", "#vakansiyalar", "#вакансии", "#vacancies",
                "#internship", "#стажировка", "#amaliyot", "#job"}
RESUME_TAGS = {"#резюме", "#rezyume", "#rezume", "#resume", "#rezum", "#rezyum", "#экспат", "#экспаты"}

# strong sign that the post is a vacancy (ru / en / uz latin / uz cyrillic)
VACANCY_CUE = re.compile(
    r"вакансия|требуется|требуются|ищем|ищется|приглашаем в команду|обязанности|требования|"
    r"мы предлагаем|vacancy|hiring|we are looking|we're looking|responsibilities|requirements|"
    r"we offer|kerak|talab|vazifalar|ish haqi|maosh|таклиф|талаб|лавозим|маош|ойлик|ишга",
    re.IGNORECASE)
SEEKER = re.compile(
    r"ищу работу|ищу вакансию|ищу\s+(?:новую\s+)?работ|в поиске работы|looking for (?:a )?(?:new )?job|"
    r"open to work|ish qidiryapman|ish izlayapman|ish qidiraman|ish izlayman|#ищуработу|#резюме|#resume",
    re.IGNORECASE)
NOT_A_JOB = re.compile(  # courses, events, ads
    r"курсы? (?:по|начина|стартуют)|набор на курс|запись на курс|регистрац|митап|meetup|конференци|"
    r"хакатон|hackathon|вебинар|webinar|скидк|промокод|kursga|kurslar|ro'yxatdan|bepul dars|"
    r"подписывайтесь|реклама",
    re.IGNORECASE)

_HASHTAG = re.compile(r"#\w+")
_PLACEHOLDER = re.compile(r"\[(?:EMAIL|PHONE|CONTACT|LINK)\]")
_NON_WORD = re.compile(r"[\W_]+")


def core_text(text: str) -> str:
    """Text without hashtags and contact placeholders (hashtags differ between reposts)."""
    return re.sub(r"\s+", " ", _PLACEHOLDER.sub(" ", _HASHTAG.sub(" ", text))).strip()


def normalise(text: str) -> str:
    return _NON_WORD.sub(" ", core_text(text).lower()).strip()


def load_raw() -> list[dict]:
    rows = []
    for path in sorted(RAW.glob("*.jsonl")):
        with path.open(encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    return rows


def is_vacancy(post: dict) -> str | None:
    """None if it is a vacancy, otherwise the reason it was dropped."""
    tags = {h.lower() for h in post["hashtags"]}
    if post["channel"] == "itmarket_uz":
        return None if tags & VACANCY_TAGS else "not_vacancy_tag"
    text = post["text"]
    has_cue = bool(VACANCY_CUE.search(text))
    if SEEKER.search(text) and not has_cue:
        return "job_seeker"
    if NOT_A_JOB.search(text) and not has_cue:
        return "ad_course_event"
    if not has_cue and not tags:   # no job words and no tags at all
        return "no_job_cue"
    return None


def shingles(norm: str) -> set[int]:
    words = norm.split()
    if len(words) < SHINGLE:
        return {hash(norm)}
    return {hash(" ".join(words[i:i + SHINGLE])) for i in range(len(words) - SHINGLE + 1)}


def drop_duplicates(posts: list[dict]) -> tuple[list[dict], int, int]:
    """Keep the earliest of identical / nearly identical posts. Returns (kept, exact, near)."""
    posts = sorted(posts, key=lambda p: (p["date"], p["channel"], p["id"]))
    seen_hash: set[str] = set()
    kept: list[dict] = []
    # per channel: inverted index shingle -> kept post numbers, and the shingle sets
    index: dict[str, dict[int, list[int]]] = {}
    sets: dict[str, list[set[int]]] = {}
    exact = near = 0
    for post in posts:
        norm = normalise(post["text"])
        digest = hashlib.sha1(norm.encode()).hexdigest()
        if digest in seen_hash:
            exact += 1
            continue
        seen_hash.add(digest)
        ch = post["channel"]
        sh = shingles(norm)
        votes = collections.Counter()
        for s in sh:
            votes.update(index.setdefault(ch, {}).get(s, ()))
        duplicate = any(n / (len(sh) + len(sets[ch][i]) - n) > NEAR_DUP_JACCARD for i, n in votes.items())
        if duplicate:
            near += 1
            continue
        sets.setdefault(ch, []).append(sh)
        number = len(sets[ch]) - 1
        for s in sh:
            index[ch].setdefault(s, []).append(number)
        kept.append(post)
    return kept, exact, near


def per_year(posts: list[dict]) -> str:
    counts = collections.Counter(p["date"][:4] for p in posts)
    return " ".join(f"{y}:{counts[y]}" for y in sorted(counts))


def main() -> tuple[list[dict], list[tuple[str, int, str]]]:
    """Returns (clean vacancies, steps) where steps = [(what was done, count after it, per-year counts)]."""
    posts = load_raw()
    steps = [("raw posts", len(posts), per_year(posts))]
    print(f"raw posts: {len(posts)}   [{per_year(posts)}]")

    reasons = collections.Counter()
    vacancies = []
    for post in posts:
        reason = is_vacancy(post)
        if reason:
            reasons[reason] += 1
        else:
            vacancies.append(post)
    print(f"after 'is it a vacancy' filter: {len(vacancies)}   dropped {dict(reasons)}")
    steps.append((f"not a vacancy dropped {dict(reasons)}", len(vacancies), per_year(vacancies)))

    long_enough = [p for p in vacancies if len(core_text(p["text"])) >= MIN_CHARS]
    print(f"after dropping short posts (<{MIN_CHARS} chars): {len(long_enough)}   dropped {len(vacancies) - len(long_enough)}")
    steps.append((f"too short (<{MIN_CHARS} chars) dropped {len(vacancies) - len(long_enough)}", len(long_enough),
                  per_year(long_enough)))

    kept, exact, near = drop_duplicates(long_enough)
    steps.append((f"duplicates and reposts dropped (exact {exact}, near {near})", len(kept), per_year(kept)))
    print(f"after exact duplicates: {len(long_enough) - exact}   dropped {exact}")
    print(f"after near duplicates (Jaccard > {NEAR_DUP_JACCARD}, same channel): {len(kept)}   dropped {near}")
    print(f"per year: {per_year(kept)}")
    print(f"per channel: {dict(collections.Counter(p['channel'] for p in kept))}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for p in kept:
            row = {k: p[k] for k in ("channel", "id", "date", "text", "hashtags")}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return kept, steps


if __name__ == "__main__":
    sys.exit(0 if main()[0] else 1)
