# Evaluation: pooling baselines

`evaluate_baselines.py` measures the three simple rankers that built the labeling pool
(keyword by skills, BM25, embeddings) against the human labels (`qrels_test.txt`).

- **Recall@50** (main metric, see `docs/DESIGN_DOC.md`): the share of resumes judged 1 or 2
  that appear in the top 50.
- **nDCG@10** (second): ranking quality of the top 10, gain `2^label - 1`.
- **judged@10 / judged@50**: the share of the top 10 / 50 that has any label.
- **p95 ms**: 95th percentile of the time of one search (for embeddings it includes
  encoding the vacancy text).

## Run

From the repo root, with the gateway running on `127.0.0.1:8000` and the imported resumes:

    pip install -r tools/labeling/requirements.txt ./packages/hr_core
    python offline/eval/evaluate_baselines.py --exclude uzdev_jobs:7662

Later add `--write` to append rows to `reports/leaderboard.csv` and save per-vacancy numbers
to `reports/experiments/search-baselines.json` (ids and numbers only).
Vacancies without any relevant resume are skipped (recall is undefined) and counted.

Tests: `python -m unittest discover -s offline/eval/tests -v`

## Caveat

These three methods built the labeling pool, so their scores are optimistic: everything
they return in the top 10 was judged (the pool was built from the top 10 of each method). A new ranker must report **judged@10**; resumes
nobody judged count as not relevant, so a new ranker with a low judged@10 is under-scored.
