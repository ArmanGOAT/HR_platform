"""Pick English IT vacancies from the collected Telegram posts for labeling."""
import argparse
import json
import random
import re
from pathlib import Path

from hr_core.language import detect_language
from hr_core.skills import extract_skills, load_skills


def read_posts(raw_dir):
    posts = []
    for path in sorted(Path(raw_dir).glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                post = json.loads(line)
                post["vacancy_id"] = f"{post['channel']}:{post['id']}"
                posts.append(post)
    return posts


def filter_posts(posts, index):
    """Keep English posts with >= 40 words and >= 2 skills; also return counts per step."""
    counts = {}
    posts = [p for p in posts if detect_language(p["text"]) == "en"]
    counts["English"] = len(posts)
    posts = [p for p in posts if len(p["text"].split()) >= 40]
    counts[">= 40 words"] = len(posts)
    for p in posts:
        p["skills"] = extract_skills(p["text"], index)
    posts = [p for p in posts if len(p["skills"]) >= 2]  # drops ads and non-IT posts
    counts[">= 2 skills"] = len(posts)
    return posts, counts


def duplicate_key(text):
    # the same vacancy is often reposted: compare the beginning only
    return re.sub(r"\s+", " ", text.lower()).strip()[:300]


def drop_duplicates(posts):
    seen = {}
    for post in sorted(posts, key=lambda p: p["date"]):  # earliest first
        seen.setdefault(duplicate_key(post["text"]), post)
    return list(seen.values())


def select(posts, n, dev, seed, exclude):
    # sort, then shuffle with a fixed seed: excluding an id keeps the rest stable
    posts = sorted(posts, key=lambda p: p["vacancy_id"])
    random.Random(seed).shuffle(posts)
    posts = [p for p in posts if p["vacancy_id"] not in exclude][:n]
    return [dict(p, split="dev" if i < dev else "test") for i, p in enumerate(posts)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/market/raw")
    ap.add_argument("--skills", default="configs/skills.json")
    ap.add_argument("--out", default="data/labeling/vacancies.json")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--dev", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--exclude", nargs="*", default=[])
    args = ap.parse_args()

    index = load_skills(args.skills)
    posts = read_posts(args.raw)
    print("posts read:", len(posts))
    posts, counts = filter_posts(posts, index)
    for name, count in counts.items():
        print(f"{name}: {count}")
    posts = drop_duplicates(posts)
    print("unique:", len(posts))

    chosen = select(posts, args.n, args.dev, args.seed, set(args.exclude))
    if len(chosen) < args.n:
        print(f"WARNING: only {len(chosen)} vacancies available, wanted {args.n}")
    result = [{"id": p["vacancy_id"], "split": p["split"], "text": p["text"], "skills": p["skills"]}
              for p in chosen]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    n_dev = sum(v["split"] == "dev" for v in result)
    print(f"selected: {len(result)} (dev {n_dev}, test {len(result) - n_dev})")


if __name__ == "__main__":
    main()
