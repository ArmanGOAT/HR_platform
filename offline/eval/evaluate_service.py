"""Evaluate every ranker of the running search service (through the gateway) on one split.

  python offline/eval/evaluate_service.py --split test --exclude uzdev_jobs:7662 --write
"""
import argparse
import csv
import json
from datetime import date
from pathlib import Path

import numpy as np
import requests

from evaluate_baselines import (ROOT, KEEP, judged_at_k, labeler_vacancies, mean, ndcg_at_k,
                                ocr_ids, read_qrels, recall_at_k)


def evaluate(api, split, exclude, skip_labeler, only=None):
    qrels = read_qrels(ROOT / "data/labeling" / f"qrels_{split}.txt")
    skip = labeler_vacancies(skip_labeler) if skip_labeler else set()
    vacancies = [v for v in json.loads((ROOT / "data/labeling/vacancies.json").read_text(encoding="utf-8"))
                 if v["id"] in qrels and v["id"] not in exclude and v["id"] not in skip
                 and max(qrels[v["id"]].values()) >= 1]  # recall needs one relevant resume
    drop = ocr_ids()
    rankers = requests.get(f"{api}/api/rankers", timeout=30).json()["items"]
    result = {}
    for r in rankers:
        if only and r["id"] not in only:
            continue
        rows, times = [], []
        for v in vacancies:
            body = {"query": v["text"], "top_k": 100, "ranker": r["id"]}  # deeper: OCR resumes are dropped
            resp = requests.post(f"{api}/api/search", json=body, timeout=120).json()
            ranked = [x["resume_id"] for x in resp["results"] if x["resume_id"] not in drop][:KEEP]
            labels = qrels[v["id"]]
            times.append(resp["took_ms"])
            rows.append((recall_at_k(ranked, labels, 50), ndcg_at_k(ranked, labels, 10),
                         judged_at_k(ranked, labels, 10)))
        result[r["id"]] = {"version": r["version"], "n": len(vacancies),
                           "recall50": mean([x[0] for x in rows]), "ndcg10": mean([x[1] for x in rows]),
                           "judged10": mean([x[2] for x in rows]), "p95_ms": float(np.percentile(times, 95)),
                           "per_vacancy_ndcg10": {v["id"]: round(x[1], 3) for v, x in zip(vacancies, rows)}}
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--skip-labeler", default=None)
    ap.add_argument("--only", nargs="*", default=None, help="ranker ids")
    ap.add_argument("--tag", default="", help="goes into the leaderboard notes, e.g. alpha 0.5")
    ap.add_argument("--json", default=None, help="save the result as json")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    result = evaluate(args.api, args.split, args.exclude, args.skip_labeler, args.only)
    print(f"{'ranker':<10}{'n':>3}{'recall@50':>10}{'ndcg@10':>9}{'judged@10':>10}{'p95 ms':>8}")
    for rid, s in result.items():
        print(f"{rid:<10}{s['n']:>3}{s['recall50']:>10.3f}{s['ndcg10']:>9.3f}{s['judged10']:>10.3f}{s['p95_ms']:>8.0f}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1), encoding="utf-8")
    if args.write:
        with open(ROOT / "reports/leaderboard.csv", "a", newline="", encoding="utf-8") as f:
            for rid, s in result.items():
                notes = (f"{args.split}, {s['n']} vacancies; judged@10 {s['judged10']:.2f}; service {args.tag}"
                         + (f"; without {args.skip_labeler}'s vacancies" if args.skip_labeler else ""))
                name = f"service-{rid}" + (f"-no-{args.skip_labeler}" if args.skip_labeler else "")
                csv.writer(f).writerow([date.today().isoformat(), name, "Arman", f"{rid} {s['version']}",
                                        round(s["recall50"], 3), round(s["ndcg10"], 3), round(s["p95_ms"]),
                                        notes.strip()])
        print("written: reports/leaderboard.csv")


if __name__ == "__main__":
    main()
