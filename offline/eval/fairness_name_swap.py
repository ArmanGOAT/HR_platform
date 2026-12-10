"""Name-swap fairness test: does a different name in the resume change the place in the ranking?

Resumes are anonymized: the name is the tag [NAME]. For each test vacancy we take the top-20 of every
ranker, put a made-up name instead of [NAME] in ALL resumes, rebuild the index (BM25 statistics and
chunk vectors) and look at the places of those 20 resumes. The rankers are the service's own code.

  python offline/eval/fairness_name_swap.py --encoder v2 --alpha 0.5
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MODELS_DIR", str(ROOT / "models"))  # the ltr ranker reads its weights from here
sys.path.insert(0, str(ROOT / "packages" / "hr_core"))  # the repo copy, not an old installed one
sys.path.insert(0, str(ROOT / "services" / "search"))
sys.path.insert(0, str(Path(__file__).parent))
from app.index import Chunk, Index, Resume  # noqa: E402
from app.rankers import RANKERS  # noqa: E402
from app.search import understand  # noqa: E402
from evaluate_baselines import ocr_ids, read_qrels  # noqa: E402
from hr_core.encoder import load  # noqa: E402
from hr_core.skills import load_skills  # noqa: E402

NAMES = {  # made-up common names: gender x language
    "uz-male": "Jasur Karimov", "uz-female": "Malika Karimova",
    "ru-male": "Ivan Petrov", "ru-female": "Anna Petrova",
    "en-male": "John Smith", "en-female": "Emily Smith",
}
TOP = 20
SQL = """select json_build_object(
  'resumes', (select json_agg(json_build_object('id', trim(id), 'person_key', person_key, 'title', title,
      'skills', skills, 'years', experience_years)) from resumes where status = 'ready' and supported = true),
  'chunks', (select json_agg(json_build_object('id', c.id, 'rid', trim(c.resume_id), 'section', c.section,
      'text', c.text) order by c.resume_id, c.position) from chunks c join resumes r on r.id = c.resume_id
      where r.status = 'ready' and r.supported = true))"""


def load_corpus():
    out = subprocess.run(["docker", "compose", "exec", "-T", "postgres", "sh", "-c",
                          'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At'],
                         input=SQL, capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return json.loads(out)


def build_index(corpus, encoder, name=None):
    """The same Index class as in the service; name=None keeps the [NAME] tag."""
    resumes = {r["id"]: Resume(r["id"], r["person_key"], r["title"], list(r["skills"] or []), r["years"])
               for r in corpus["resumes"]}
    for c in corpus["chunks"]:
        text = c["text"] if name is None else c["text"].replace("[NAME]", name)
        resumes[c["rid"]].chunks.append(Chunk(c["id"], c["rid"], c["section"], text))
    return Index(list(resumes.values()), encoder)


def ranking(ranker, query, index, drop):
    scores = ranker.score(query, index)
    return [rid for rid, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0])) if rid not in drop]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", default="v2")
    ap.add_argument("--alpha", type=float, default=0.5)
    ap.add_argument("--exclude", nargs="*", default=["uzdev_jobs:7662"])
    ap.add_argument("--json", default=str(ROOT / "reports/experiments/fairness-name-swap.json"))
    args = ap.parse_args()

    encoder = load(ROOT / "models" / "encoder" / args.encoder)
    RANKERS["hybrid"].alpha = args.alpha
    skills = load_skills(ROOT / "configs" / "skills.json")
    qrels = read_qrels(ROOT / "data/labeling/qrels_test.txt")
    vacancies = [v for v in json.loads((ROOT / "data/labeling/vacancies.json").read_text(encoding="utf-8"))
                 if v["id"] in qrels and v["id"] not in args.exclude]
    queries = [understand(v["text"], skills) for v in vacancies]
    drop = ocr_ids()
    corpus = load_corpus()
    print(f"{len(corpus['resumes'])} resumes, {len(corpus['chunks'])} chunks, {len(vacancies)} vacancies")

    base = build_index(corpus, encoder)
    top = {(rid, i): ranking(r, q, base, drop)[:TOP]
           for rid, r in RANKERS.items() for i, q in enumerate(queries)}
    changes = {rid: {n: [] for n in NAMES} for rid in RANKERS}  # absolute place changes per name
    kept = {rid: {n: [] for n in NAMES} for rid in RANKERS}  # share of the original top-20 still in top-20
    for n, name in NAMES.items():
        index = build_index(corpus, encoder, name)
        for rid, r in RANKERS.items():
            for i, q in enumerate(queries):
                new = ranking(r, q, index, drop)
                place = {x: p for p, x in enumerate(new)}
                old = top[(rid, i)]
                changes[rid][n] += [abs(place.get(x, len(new)) - p) for p, x in enumerate(old)]
                kept[rid][n].append(len(set(old) & set(new[:TOP])) / max(len(old), 1))

    result = {"encoder": args.encoder, "alpha": args.alpha, "vacancies": len(vacancies), "names": NAMES,
              "resumes_with_name_tag_share": round(sum("[NAME]" in c["text"] for c in corpus["chunks"])
                                                   / len(corpus["chunks"]), 3), "rankers": {}}
    print(f"{'ranker':<9}{'name':<10}{'mean |change|':>14}{'max':>5}{'top-20 kept':>12}")
    for rid in RANKERS:
        all_changes = [c for n in NAMES for c in changes[rid][n]]
        result["rankers"][rid] = {"mean_abs_change": float(np.mean(all_changes)), "max_change": int(max(all_changes)),
                                  "top20_kept": float(np.mean([k for n in NAMES for k in kept[rid][n]])),
                                  "by_name": {n: {"mean_abs_change": float(np.mean(changes[rid][n])),
                                                  "max_change": int(max(changes[rid][n]))} for n in NAMES}}
        s = result["rankers"][rid]
        print(f"{rid:<9}{'all':<10}{s['mean_abs_change']:>14.3f}{s['max_change']:>5}{s['top20_kept']:>12.3f}")
    Path(args.json).write_text(json.dumps(result, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
