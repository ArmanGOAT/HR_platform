"""Pairwise LTR: train, 5-fold CV by vacancy, save models/ltr/weights.json.

  python offline/eval/train_ltr.py [--latency] [--write]
Features come from the search service (POST /features, numbers only); resume text never leaves it.
"""
import argparse
import csv
import itertools
import json
import subprocess
from datetime import date
from pathlib import Path

import numpy as np
import requests
from sklearn.linear_model import LogisticRegression

from evaluate_baselines import (KEEP, ROOT, judged_at_k, labeler_vacancies, mean, ndcg_at_k, ocr_ids,
                                read_qrels, recall_at_k)

# runs inside the search container: reads vacancies from stdin, prints candidates and feature numbers
FETCH = """
import json, sys, urllib.request as u
out = {}
for v in json.load(sys.stdin):
    req = u.Request("http://localhost:8001/features", json.dumps({"query": v["text"]}).encode(), {"Content-Type": "application/json"})
    out[v["id"]] = json.load(u.urlopen(req))
print(json.dumps(out))
"""


def load_data():
    qrels = {**read_qrels(ROOT / "data/labeling/qrels_dev.txt"), **read_qrels(ROOT / "data/labeling/qrels_test.txt")}
    vacancies = [v for v in json.loads((ROOT / "data/labeling/vacancies.json").read_text(encoding="utf-8"))
                 if v["id"] in qrels and v["id"] != "uzdev_jobs:7662" and max(qrels[v["id"]].values()) >= 1]
    out = subprocess.run(["docker", "compose", "exec", "-T", "search", "python", "-c", FETCH], cwd=ROOT,
                         input=json.dumps(vacancies), capture_output=True, text=True, check=True).stdout
    drop = ocr_ids()
    data = {}
    for vid, f in json.loads(out).items():
        keep = [i for i, r in enumerate(f["ids"]) if r not in drop]
        data[vid] = ([f["ids"][i] for i in keep], np.array(f["x"])[keep], f["names"])
    return qrels, data


def train(vids, qrels, data, mu, sd, C=1.0, keep=slice(None)):
    """w from pairs (a, b) of one vacancy with label_a > label_b: w.(x_a - x_b) > 0."""
    diffs = []
    for v in vids:
        ids, x, _ = data[v]
        z = ((x - mu) / sd)[:, keep]
        rows = [(z[i], qrels[v][r]) for i, r in enumerate(ids) if r in qrels[v]]
        diffs += [a - b for (a, la), (b, lb) in itertools.permutations(rows, 2) if la > lb]
    d = np.array(diffs)
    model = LogisticRegression(C=C, fit_intercept=False).fit(np.vstack([d, -d]), [1] * len(d) + [0] * len(d))
    return model.coef_[0], len(d)


def metrics(ids, score, labels):
    ranked = [ids[i] for i in sorted(range(len(ids)), key=lambda i: (-score[i], ids[i]))][:KEEP]
    return [recall_at_k(ranked, labels, 50), ndcg_at_k(ranked, labels, 10), judged_at_k(ranked, labels, 10)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drop", default=None, choices=["encoder"], help="feature to leave out of the saved weights.json, e.g. encoder")
    ap.add_argument("--latency", action="store_true", help="p95 of the service rankers (restart search after training)")
    ap.add_argument("--write", action="store_true", help="append to reports/leaderboard.csv")
    args = ap.parse_args()
    qrels, data = load_data()
    names = next(iter(data.values()))[2]
    vids = sorted(data)
    allx = np.vstack([data[v][1] for v in vids])
    mu, sd = allx.mean(0), allx.std(0) + 1e-9
    rng = np.random.RandomState(0)
    order = list(rng.permutation(vids))
    folds = [order[i::5] for i in range(5)]
    keep = [i for i, n in enumerate(names) if n != "encoder"]  # the variant without the encoder feature

    scores = {}  # ranker -> {vacancy: metrics}; the same candidate sets for every ranker
    for held in folds:
        w, _ = train([v for v in vids if v not in held], qrels, data, mu, sd)
        w2 = train([v for v in vids if v not in held], qrels, data, mu, sd, keep=keep)[0]
        for v in held:
            ids, x, _ = data[v]
            col = dict(zip(names, x.T))
            for rid, s in {"keyword": col["matched"], "bm25": col["bm25"], "encoder": col["encoder"],
                           "hybrid": 0.5 * col["bm25"] + 0.5 * col["encoder"], "ltr": ((x - mu) / sd) @ w,
                           "ltr-no-encoder": ((x - mu) / sd)[:, keep] @ w2}.items():
                scores.setdefault(rid, {})[v] = metrics(ids, s, qrels[v])
    nozima = labeler_vacancies("Nozima")
    cv = {}
    for rid, per in scores.items():
        for group, group_vids in (("all", vids), ("without_Nozima", [v for v in vids if v not in nozima])):
            m = np.array([per[v] for v in group_vids])
            cv.setdefault(group, {})[rid] = {"n": len(group_vids), "recall50": m[:, 0].mean(), "ndcg10": m[:, 1].mean(),
                                             "judged10": m[:, 2].mean()}
    # final models on all labeled vacancies: with all features and without the encoder
    w, n_pairs = train(vids, qrels, data, mu, sd)
    w2 = train(vids, qrels, data, mu, sd, keep=keep)[0]
    full = {"features": names, "mean": mu.tolist(), "std": sd.tolist(), "weights": w.tolist()}
    small = {"features": [names[i] for i in keep], "mean": mu[keep].tolist(), "std": sd[keep].tolist(), "weights": w2.tolist()}
    (ROOT / "models/ltr").mkdir(exist_ok=True)
    (ROOT / "models/ltr/weights-with-encoder.json").write_text(json.dumps(full, indent=1))
    (ROOT / "models/ltr/weights.json").write_text(json.dumps(small if args.drop else full, indent=1))

    old = ROOT / "reports/experiments/search-ltr.json"
    p95 = json.loads(old.read_text())["p95_ms"] if old.exists() else {}  # keep what was measured before
    with_encoder_ms = p95.get("ltr")
    if args.latency:
        api = "http://127.0.0.1:8000"
        for r in requests.get(f"{api}/api/rankers").json()["items"]:
            times = [requests.post(f"{api}/api/search", json={"query": next(x for x in json.loads(
                (ROOT / "data/labeling/vacancies.json").read_text(encoding="utf-8")) if x["id"] == v)["text"],
                "top_k": 100, "ranker": r["id"]}).json()["took_ms"] for v in vids]
            p95[r["id"]] = float(np.percentile(times, 95))
        if args.drop:  # the service now serves the variant without the encoder
            p95["ltr-no-encoder"], p95["ltr"] = p95["ltr"], with_encoder_ms
    result = {"cv": cv, "weights": dict(zip(names, w.round(3).tolist())),
              "weights_no_encoder": dict(zip(small["features"], w2.round(3).tolist())), "pairs": n_pairs, "p95_ms": p95,
              "per_vacancy_ndcg10": {r: {v: round(m[1], 3) for v, m in per.items()} for r, per in scores.items()}}
    (ROOT / "reports/experiments/search-ltr.json").write_text(json.dumps(result, indent=1, default=float))
    for g, rows in cv.items():
        for rid, s in rows.items():
            print(f"{g:<15}{rid:<9}n={s['n']} R@50 {s['recall50']:.3f} nDCG@10 {s['ndcg10']:.3f} J@10 {s['judged10']:.2f}")
    print("pairs", n_pairs, "weights", result["weights"], "p95", p95)
    if args.write:
        with open(ROOT / "reports/leaderboard.csv", "a", newline="", encoding="utf-8") as f:
            for g, rows in cv.items():
                for rid, s in rows.items():
                    if rid != "ltr-no-encoder":
                        continue  # the other rows are already in the leaderboard
                    note = f"5-fold CV by vacancy, {s['n']} vacancies{', without Nozima' if g != 'all' else ''}; judged@10 {s['judged10']:.2f}"
                    csv.writer(f).writerow([date.today().isoformat(), f"cv-{rid}" + ("-no-Nozima" if g != "all" else ""),
                                            "Arman", rid, round(s["recall50"], 3), round(s["ndcg10"], 3),
                                            round(p95.get(rid, 0)), note])


if __name__ == "__main__":
    main()
