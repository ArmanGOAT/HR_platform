# Market radar: Telegram collector

Downloads the text of posts from the public IT-vacancy channels `uzdev_jobs` and
`itmarket_uz`, removes recruiter contacts and saves the posts as JSONL.

## Run

From the repo root, with `TG_API_ID` / `TG_API_HASH` in `.env` and the existing
`session.session` in the root (no new login):

    pip install -r offline/market/requirements.txt
    python offline/market/collect_telegram.py                 # both channels
    python offline/market/collect_telegram.py --limit 50      # quick test run
    python offline/market/collect_telegram.py --channels uzdev_jobs --out data/market/raw

Output: `data/market/raw/<channel>.jsonl` (git-ignored). One post per line:
`channel`, `id`, `date` (UTC), `text`, `hashtags`, `has_media`, `forwarded`,
`collected_at`, `collector_version`. Hashtags stay in `text` and are also copied
to `hashtags`.

Runs are incremental: the next run fetches only posts newer than the largest `id`
in the file, so an interrupted run (Ctrl+C) can simply be started again.

## Privacy

- Contacts (e-mails, phones, `@usernames`, t.me links, other links, and contacts
  hidden behind text links or mentions) are replaced with `[EMAIL]`, `[PHONE]`,
  `[CONTACT]`, `[LINK]` before anything is written. The original text is never stored.
- The collector never prints post text or any contact value, only counts.
- Do not commit `.env`, `session.session` or anything under `data/`.

## Tests

    python3 -m unittest discover -s offline/market/tests -v

## Pipeline: clean, parse, aggregate, forecast

One command from the repo root (needs `hr_core`, numpy, scikit-learn, and the docker compose stack running for resumes and Postgres):

    python offline/market/run_pipeline.py            # takes about 2 minutes
    python offline/market/run_pipeline.py --no-db    # no Postgres: reports only, no supply / gap index

Safe to re-run: the market tables are created if missing, then truncated and reloaded in one transaction.

| file | step |
|---|---|
| `clean.py` | drop non-vacancies, short posts, exact and near duplicates -> `data/market/clean/vacancies.jsonl` |
| `parse.py` | skills (hr_core), level, work format, language, keyword role baseline, hashtag labels |
| `role_models.py` | three role parsers: keywords, TF-IDF + logistic regression, own numpy neural net; time split |
| `aggregate.py` | share, demand, supply, gap index, growth per year / quarter; similar skills (PPMI cosine) |
| `forecast.py` | naive, linear trend, gradient boosting (GRU not built); backtest 2024-2025, final check 2026, forecast 2027 |
| `reports.py` | writes `reports/experiments/market-*.md` and `.json` |
| `db.py`, `market_tables.sql` | reads resumes and loads the tables through `docker compose exec postgres psql` |

Tables (same DDL at the end of `infra/postgres/init.sql`): `vacancies` (no text, no contacts), `market_quarterly`,
`market_yearly`, `market_forecast`, `skill_neighbors`, `market_meta`.

Definitions: share = vacancies with the skill or role / all vacancies of the period; supply = resumes with the skill
(one per person) and `supply_share` its share of all resumes of the period; `gap_index` = share / supply_share (empty
if fewer than 3 resumes); `growth` = share vs the same period a year earlier (empty if fewer than 6 vacancies then).
2018 (from July) and 2026 (to early December) are incomplete years: compare shares, not counts.
