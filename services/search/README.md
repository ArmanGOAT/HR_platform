# Search service

Holds all `ready` + `supported` resumes in memory and ranks them for a vacancy text.
The index is loaded from Postgres at startup; a background thread checks every 30 s
(count and last `processed_at` of ready resumes) and reloads it when something changed.

## Endpoints (internal, port 8001; the gateway proxies `/api/search` and `/api/rankers`)

- `GET /health`: status, default ranker, number of indexed resumes.
- `POST /features`: internal, not proxied by the gateway. Candidates of a query and their feature numbers (no text), used by `offline/eval/train_ltr.py`.
- `GET /rankers`: `{ default, items: [{id, name, version, description}] }`.
- `POST /search`: body as in `docs/API.md` (`query`, `top_k` 1..200, `ranker`, `filters.min_experience_years`).
  Returns top-k with `score`, `matched_terms` (skills in both), `missing_terms` (in the vacancy, not in the resume),
  one highlight (best chunk, anonymized text, `spans` = `[start, end)` offsets) and the ranker used.
  One resume per person (`person_key`): the best one is kept. `evidence` is always `null`. Each search is logged as
  `ranker, took_ms, result count`, never the text.

## Rankers (`app/rankers/`)

| id | what it does |
|---|---|
| `keyword` | counts vacancy skills (`configs/skills.json`) that the resume lists |
| `bm25` | our own BM25 (`app/bm25.py`, k1=1.5, b=0.75) over chunks; a resume scores as its best chunk (max, not sum) |
| `encoder` | our numpy encoder (`hr_core/encoder.py`, weights in `models/encoder/<encoder_version>`); cosine to chunks, resume = best chunk |
| `hybrid` | `hybrid_alpha` * BM25 + (1 - alpha) * encoder, each min-max normalised over the candidates |

| `ltr` | pairwise learning-to-rank (`app/rankers/ltr.py`): a linear model over `matched`, `coverage`, `missing`, `bm25`, `log_chunks`; weights in `models/ltr/weights.json`, the features used are the ones named in that file. Candidates: union of the top-100 of keyword, BM25 and encoder |

`encoder` and `hybrid` are listed only if the encoder files exist, `ltr` only if `models/ltr/weights.json` exists (`./models` is mounted read-only).
The served `ltr` has no encoder feature: with it the name-swap test moved candidates too much (1.45 places on average against 0.19 without). The old weights are `models/ltr/weights-with-encoder.json`.
The default in `configs/serving.json` is `ltr` (`encoder_version` v2, `hybrid_alpha` 0.5). Results: `reports/experiments/search-ltr.md`, `search-eval.md`.

Switch the default (one of `keyword`, `bm25`, `encoder`, `hybrid`, `ltr`): edit `"ranker"` in `configs/serving.json` and `docker compose restart search`.
Per request: send `"ranker": "bm25"` in the body. An unknown id gives `400 unknown_ranker`.

## Notes

- Filter `min_experience_years` lets resumes with unknown experience pass (ingest does not fill it yet).
- Tokenizer: `packages/hr_core/hr_core/tokenize.py` (keeps `c++`, `c#`, `.net`, `node.js`; drops `[EMAIL]`-style tags and stopwords).

## Tests (no database needed)

    cd services/search
    PYTHONPATH=../../packages/hr_core python -m unittest discover -s tests -t .
