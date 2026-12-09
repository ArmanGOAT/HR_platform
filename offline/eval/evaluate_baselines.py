"""Evaluate the three pooling rankers (keyword, BM25, embeddings) against the qrels."""
import argparse
import csv
import json
import math
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "labeling"))
import build_pack as bp  # noqa: E402  (rankers are reused, not copied)

DEPTH = 100  # ranked deeper, then OCR resumes are dropped and the list is cut to 50
KEEP = 50


def ocr_ids():
    """Resumes read by OCR: they were not in the labeling pool, so they are removed from every ranking."""
    out = subprocess.run(
        ["docker", "compose", "exec", "-T", "postgres", "sh", "-c",
         'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select id from resumes where ocr_used"'],
        capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return {line.strip() for line in out.splitlines() if line.strip()}


def labeler_vacancies(name):
    """Vacancy ids judged by one labeler (for the robustness run without that labeler)."""
    path = ROOT / "data" / "labeling" / "labels" / f"labels_{name}.json"
    return {x["vacancy_id"] for x in json.loads(path.read_text(encoding="utf-8"))["labels"]}


# ---------- metrics (pure functions) ----------

def read_qrels(path):
    """TREC lines 'vacancy_id 0 resume_id label' -> {vacancy_id: {resume_id: label}}."""
    qrels = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            vacancy_id, _, resume_id, label = line.split()
            qrels.setdefault(vacancy_id, {})[resume_id] = int(label)
    return qrels


def recall_at_k(ranked, labels, k):
    relevant = {r for r, label in labels.items() if label >= 1}
    return len(relevant & set(ranked[:k])) / len(relevant)


def dcg(gains):
    # rank 1 has discount 1/log2(2), rank 2 has 1/log2(3), ...
    return sum(g / math.log2(rank + 1) for rank, g in enumerate(gains, start=1))


def ndcg_at_k(ranked, labels, k):
    gains = [2 ** labels.get(r, 0) - 1 for r in ranked[:k]]  # unjudged counts as 0
    ideal = sorted((2 ** label - 1 for label in labels.values()), reverse=True)[:k]
    return dcg(gains) / dcg(ideal) if dcg(ideal) > 0 else 0.0


def judged_at_k(ranked, labels, k):
    top = ranked[:k]
    return sum(r in labels for r in top) / len(top) if top else 0.0


# ---------- rankers: each returns the top resume ids for one vacancy ----------

def make_rankers(resumes, model_name):
    from fastembed import TextEmbedding  # imported here so the tests never load it
    model = TextEmbedding(model_name=model_name)
    owners = [r["id"] for r in resumes for _ in r["chunks"]]
    chunk_vecs = np.array(list(model.embed([c["text"] for r in resumes for c in r["chunks"]])))
    bm25 = bp.make_bm25_ranker(resumes)

    def embeddings(vacancy):  # the query is encoded inside the call: it is part of the latency
        vec = next(iter(model.embed([vacancy["text"]])))
        return bp.rank_by_vectors(vec, chunk_vecs, owners, DEPTH)

    return {"keyword": lambda v: bp.rank_keyword(v["skills"], resumes, DEPTH),
            "bm25": lambda v: bm25(v["text"], DEPTH),
            "embeddings": embeddings}


def evaluate(rankers, vacancies, qrels, drop=frozenset()):
    """Per method: list of (vacancy_id, recall, ndcg, judged10, judged50) and latencies in ms."""
    rows = {method: [] for method in rankers}
    times = {method: [] for method in rankers}
    for v in vacancies:
        labels = qrels[v["id"]]
        for method, rank in rankers.items():
            start = time.perf_counter()
            ranked = [r for r in rank(v) if r not in drop][:KEEP]
            times[method].append((time.perf_counter() - start) * 1000)
            rows[method].append((v["id"], recall_at_k(ranked, labels, 50),
                                 ndcg_at_k(ranked, labels, 10),
                                 judged_at_k(ranked, labels, 10), judged_at_k(ranked, labels, 50)))
    return rows, times


def mean(values):
    return sum(values) / len(values)


def summary(rows, latencies):
    p95 = float(np.percentile(latencies, 95))
    return {"recall": mean([r[1] for r in rows]), "ndcg": mean([r[2] for r in rows]),
            "judged10": mean([r[3] for r in rows]), "judged50": mean([r[4] for r in rows]),
            "p95": p95}


# ---------- output ----------

def write_files(stats, rows, qrels_name, n_vacancies, skipped_by=None):
    suffix = f"-without-{skipped_by}" if skipped_by else ""
    names = {"keyword": "keyword", "bm25": "bm25", "embeddings": "embeddings-minilm"}
    with open(ROOT / "reports" / "leaderboard.csv", "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for method, s in stats.items():
            notes = (f"{qrels_name}, {n_vacancies} vacancies; judged@50 {s['judged50']:.2f}; "
                     "pooled ranker (built the labeling pool)")
            if skipped_by:
                notes += f"; without {skipped_by}'s vacancies"
            writer.writerow([date.today().isoformat(), f"baseline-{method}{suffix}", "Arman",
                             names[method], round(s["recall"], 3), round(s["ndcg"], 3),
                             round(s["p95"]), notes])
    per_vacancy = [{"vacancy_id": r[0], "method": method, "recall@50": round(r[1], 3),
                    "ndcg@10": round(r[2], 3)} for method, rs in rows.items() for r in rs]
    path = ROOT / "reports" / "experiments" / f"search-baselines{suffix}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(per_vacancy, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qrels", default="data/labeling/qrels_test.txt")
    ap.add_argument("--vacancies", default="data/labeling/vacancies.json")
    ap.add_argument("--pool", default="data/labeling/pool.json")
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--skip-labeler", default=None)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    qrels = read_qrels(args.qrels)
    all_vacancies = json.loads(Path(args.vacancies).read_text(encoding="utf-8"))
    in_qrels = [v for v in all_vacancies if v["id"] in qrels]
    skip = labeler_vacancies(args.skip_labeler) if args.skip_labeler else set()
    kept = [v for v in in_qrels if v["id"] not in args.exclude and v["id"] not in skip]
    excluded = len(in_qrels) - len(kept)
    evaluated = [v for v in kept if max(qrels[v["id"]].values()) >= 1]  # recall needs one
    skipped = len(kept) - len(evaluated)

    model_name = json.loads(Path(args.pool).read_text(encoding="utf-8"))["model"]
    rankers = make_rankers(bp.load_resumes(args.api), model_name)
    rows, times = evaluate(rankers, evaluated, qrels, ocr_ids())
    stats = {m: summary(rows[m], times[m]) for m in rankers}

    print(f"vacancies: {len(evaluated)} evaluated, {skipped} skipped (no relevant), "
          f"{excluded} excluded")
    print(f"{'method':<12}{'recall@50':>10}{'ndcg@10':>9}{'judged@10':>10}{'judged@50':>10}{'p95 ms':>8}")
    for m, s in stats.items():
        print(f"{m:<12}{s['recall']:>10.3f}{s['ndcg']:>9.3f}{s['judged10']:>10.3f}"
              f"{s['judged50']:>10.3f}{s['p95']:>8.0f}")
    if args.write:
        write_files(stats, rows, Path(args.qrels).stem.replace("qrels_", ""), len(evaluated), args.skip_labeler)
        print("written: reports/leaderboard.csv, reports/experiments/search-baselines.json")


if __name__ == "__main__":
    main()
