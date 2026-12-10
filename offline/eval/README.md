# Evaluation

Scripts: `evaluate_baselines.py` (pool baselines), `evaluate_service.py` (every ranker of the running service), `train_ltr.py` (learning-to-rank), `fairness_name_swap.py` (name-swap test). Labels: `data/labeling/qrels_dev.txt` and `qrels_test.txt` (not in git). Reports: `reports/experiments/search-eval.md`, `search-ltr.md`, `fairness-name-swap.md`; rows in `reports/leaderboard.csv`.

## Pooling baselines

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

## Service rankers on the test split

    python offline/eval/evaluate_service.py --split test --exclude uzdev_jobs:7662 --write

Needs the stack running. Options: `--split dev|test`, `--only <ranker ids>`, `--skip-labeler <name>` (robustness run without one labeler), `--tag`, `--json`, `--write`.
OCR resumes are removed from every ranking (they were not in the labeling pool); each ranker is asked for top 100 and the list is cut to 50.

## Learning-to-rank

    python offline/eval/train_ltr.py                # 6 features, 5-fold CV by vacancy, saves models/ltr/weights.json
    python offline/eval/train_ltr.py --drop encoder # the served variant, 5 features
    python offline/eval/train_ltr.py --latency --write

Features come from the service (`POST /features`). `--latency` measures p95 (restart `search` after training), `--write` appends to the leaderboard.
Result: ltr without the encoder has Recall@50 0.722 and nDCG@10 0.565 in CV over 39 vacancies (keyword 0.665 / 0.680).

## Name-swap fairness

    python offline/eval/fairness_name_swap.py --encoder v2 --alpha 0.5

Replaces `[NAME]` by six made-up names, rebuilds the index and measures how the places of the top-20 change. Mean place change: keyword 0.00, BM25 0.55, encoder 21.66, hybrid 4.85, ltr with the encoder feature 1.45, ltr without it (served) 0.19.
This test blocked the encoder variant of `ltr`.

## Caveat

Pool bias applies to every number in this folder. These three methods built the labeling pool, so their scores are optimistic: everything
they return in the top 10 was judged (the pool was built from the top 10 of each method). A new ranker must report **judged@10**; resumes
nobody judged count as not relevant, so a new ranker with a low judged@10 is under-scored.
