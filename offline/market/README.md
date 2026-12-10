# Market radar

Contents: the Telegram collector, then the pipeline (clean, parse, role models, aggregate, forecast), then external open data. Reports: `reports/experiments/market-*.md`.

## Telegram collector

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
| `forecast.py` | naive, linear trend, gradient boosting (GRU not built); backtest 2024-2025, final check 2026, forecast 2027. The naive forecast is chosen: nothing beat it; the 80 % interval covered 48.8 % of series on 2026 |
| `reports.py` | writes `reports/experiments/market-*.md` and `.json` |
| `db.py`, `market_tables.sql` | reads resumes and loads the tables through `docker compose exec postgres psql` |

Tables (same DDL at the end of `infra/postgres/init.sql`): `vacancies` (no text, no contacts), `market_quarterly`,
`market_yearly`, `market_forecast`, `skill_neighbors`, `market_meta`, `market_external`.

Results in short: 11,613 raw posts, 7,150 after cleaning; role parser macro-F1 on 2026 is 0.663 (keywords), 0.868 (TF-IDF + logistic regression), 0.860 (own numpy network, chosen on 2025). Not done: GRU, skip-gram skill embeddings (similar skills use PPMI + cosine), hand check of ~200 posts, hh.uz.

Definitions: share = vacancies with the skill or role / all vacancies of the period; supply = resumes with the skill
(one per person) and `supply_share` its share of all resumes of the period; `gap_index` = share / supply_share (empty
if fewer than 3 resumes); `growth` = share vs the same period a year earlier (empty if fewer than 6 vacancies then).
2018 (from July) and 2026 (to early December) are incomplete years: compare shares, not counts.

## External open data (context for the forecast)

Collectors in `offline/market/external/`, one small file per source (no key, no personal data, public statistics only).
Each caches its raw response in `data/market/external/<source>.json` (git-ignored); a re-run does not fetch again, delete the file to refresh.

| file | source | series |
|---|---|---|
| `weather.py` | Open-Meteo archive | monthly mean temperature in Tashkent, 2018-07 .. now |
| `worldbank.py` | World Bank API v2, UZB | GDP growth, ICT service exports, internet users %, population 15-64 (missing recent years: last value carried forward) |
| `cbu.py` | Central Bank of Uzbekistan | USD/UZS on the 15th of each month -> yearly average |
| `stackexchange.py` | Stack Exchange API | Stack Overflow questions per year per tag (25 skills), as share of all questions |
| `github.py` | GitHub search API (anonymous, 6.5 s between calls, first run about 11 minutes) | accounts with `location:Uzbekistan` by language, cumulative by creation year |

`experiments.py` writes `reports/experiments/market-external.md` / `.json`: (A) seasonality and temperature (no clear seasonality, correlation with temperature -0.02: the weather hypothesis is rejected), (B) forecast ablation with external features (no variant beats naive by 0.1 pp in both 2024 and 2025: external data does not help).
Table `market_external` (source, series, period, value) holds all rows; `market_meta` gets `external_<source>` = `rows|from|to`.

One command for everything (the market pipeline above, then the external data, experiments and Postgres load):

    python offline/market/run_pipeline.py

Only the external part (needs the market tables in Postgres):

    python offline/market/external/experiments.py
