"""Build training pairs WITHOUT human labels (labels in data/labeling are never read).

Every pair is (doc_id, text_a, text_b). The doc_id is used to split train/validation
by document, so two pairs of one vacancy/resume never land on both sides (no leakage).
"""
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "hr_core"))
from hr_core.skills import extract_skills, load_skills  # noqa: E402

RESUME_TAGS = ("резюме", "rezyume", "rezume")  # resume posts contain names: skip them
HASHTAG = re.compile(r"#\w+")


# ---------- vacancy posts: (title + tags) <-> body ----------

def vacancy_posts():
    posts = []
    for path in sorted((ROOT / "data/market/raw").glob("*.jsonl")):
        for line in open(path, encoding="utf-8"):
            p = json.loads(line)
            tags = [t.lower().lstrip("#") for t in p["hashtags"]]
            if any(t in RESUME_TAGS for t in tags):
                continue
            lines = [x.strip() for x in HASHTAG.sub(" ", p["text"]).split("\n") if x.strip()]
            if len(lines) < 3:
                continue
            body = " ".join(lines[1:])
            if len(body.split()) < 15:
                continue
            posts.append({"id": f'{p["channel"]}:{p["id"]}', "title": lines[0], "tags": tags, "body": body})
    return posts


def vacancy_pairs(posts):
    # generic tags (#vacancy...) carry no signal, but topic tags (#python) do
    generic = {"вакансия", "vacancy", "vakansiya"}
    return [(p["id"], " ".join([t for t in p["tags"] if t not in generic] + [p["title"]]), p["body"])
            for p in posts]


# ---------- resumes: chunk <-> another chunk of the same resume ----------

def load_resumes(api, cache):
    """Resumes come from the gateway; an optional cache file must live outside the repo (personal data)."""
    if cache and cache.exists():
        return json.load(open(cache))

    def get(url):
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.load(r)
    ids, offset = [], 0
    while True:
        page = get(f"{api}/api/resumes?status=ready&language=en&limit=200&offset={offset}")
        ids += [i["id"] for i in page["items"]]
        offset += 200
        if offset >= page["total"] or not page["items"]:
            break
    out = []
    for rid in ids:
        d = get(f"{api}/api/resumes/{rid}")
        out.append({"id": d["id"], "chunks": [{"section": c["section"], "text": c["text"]} for c in d["chunks"]]})
    if cache:
        json.dump(out, open(cache, "w"))
    return out


def resume_pairs(resumes, rng, per_resume=6):
    pairs = []
    for r in resumes:
        texts = [c["text"] for c in r["chunks"] if len(c["text"].split()) >= 5]
        if len(texts) < 2:
            continue
        for _ in range(per_resume):
            a, b = rng.sample(texts, 2)  # two different chunks of the same person
            pairs.append((r["id"], a, b))
    return pairs


# ---------- optional weak cross-domain pairs: vacancy <-> resume chunk by rare skills ----------

def cross_pairs(posts, resumes, rng, max_pairs=8000):
    index = load_skills(ROOT / "configs/skills.json")
    chunks = []  # (resume_id, text, skill set)
    for r in resumes:
        for c in r["chunks"]:
            s = set(extract_skills(c["text"], index))
            if s:
                chunks.append((r["id"], c["text"], s))
    df = Counter(s for _, _, ss in chunks for s in ss)
    by_skill = {}
    for i, (_, _, ss) in enumerate(chunks):
        for s in ss:
            by_skill.setdefault(s, []).append(i)
    pairs = []
    for p in posts:
        vs = set(extract_skills(p["title"] + " " + p["body"], index)) & set(df)
        if not vs:
            continue
        # rare skills weigh more: score = sum of 1/df over shared skills
        score = Counter()
        for s in vs:
            for i in by_skill[s]:
                score[i] += 1.0 / df[s]
        best = max(score, key=lambda i: (score[i], rng.random()))
        pairs.append((p["id"], p["title"] + " " + p["body"], chunks[best][1]))
    rng.shuffle(pairs)
    return pairs[:max_pairs]


def split(pairs, rng, val_share=0.1):
    """Hold out whole documents."""
    ids = sorted({p[0] for p in pairs})
    rng.shuffle(ids)
    val_ids = set(ids[: int(len(ids) * val_share)])
    train = [p for p in pairs if p[0] not in val_ids]
    val = [p for p in pairs if p[0] in val_ids]
    return train, val
