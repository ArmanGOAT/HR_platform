# Notebooks

Aggregate numbers and charts only (no resume or vacancy texts). They read saved results and retrain nothing.

- `01_data_overview.ipynb` - resumes by status and language (gateway `/api/stats`), vacancies after each cleaning step and per year (`reports/experiments/market-cleaning.json`).
- `02_market_radar.ipynb` - role parser and forecast tables and charts (`market-role-parser.json`, `market-forecast.json`), top skills and role shares by year (gateway `/api/market/*`).

Run: `pip install pandas matplotlib requests jupyter`, then `jupyter notebook notebooks/`.
The gateway (`docker compose up`) is needed only for the resume and API charts; without it those cells print a note.
- `03_encoder_training.ipynb` - own encoder: loss and validation recall@1 / MRR per epoch for v1 and v2, comparison with TF-IDF (`reports/experiments/encoder-v1.json`, `encoder-v2.json`).
- `04_search_evaluation.ipynb` - search on human labels: label distribution, test leaderboard (nDCG@10, Recall@50, judged@10), alpha tuning on dev, run without one labeler, name-swap fairness (`search-eval.json`, `fairness-name-swap.json`). It also reads the learning-to-rank results (`search-ltr.json`).
