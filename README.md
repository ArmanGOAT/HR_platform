# HR Platform

A platform for matching IT candidates to job descriptions. Candidates upload their resumes;
HR pastes a job description and gets the top 50 relevant candidates with an explanation of what matched.
A market radar shows which skills and roles the Uzbek IT job market asks for, how many candidates have them,
and forecasts demand for the next year.

Course project, Artificial Intelligence [SOC4040], Inha University in Tashkent, Fall 2026.

| Document | What it covers |
|---|---|
| [docs/DESIGN_DOC.md](docs/DESIGN_DOC.md) | Problem space and solution space, with the results (in Russian) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Services, storage, flows, deployment (in Russian) |
| [docs/API.md](docs/API.md) | Contract between the web app and the gateway |
| [docs/SETUP.md](docs/SETUP.md) | Step-by-step local setup for the team, with the data bundle (in Russian) |

What is built: upload (PDF, DOCX, scans and photos through OCR), anonymization, search with five rankers
(keyword, own BM25, own encoder, hybrid, learning-to-rank; default `ltr`, which does not use the encoder because the name-swap fairness test blocked the encoder variant) with matched and missing skills and highlights,
and a market radar (demand, supply, gap index, one-year forecast). Results and numbers: `reports/experiments/*.md`
and `reports/leaderboard.csv`.

## Quick start

Requirements: Docker Desktop (running).

```bash
cp .env.example .env        # then set your own passwords in .env
docker compose up --build
```

Then open:

| What | Address |
|---|---|
| Web app | http://localhost:3000 |
| Gateway health | http://localhost:8000/api/health |
| MinIO console (development) | http://localhost:9001 |

All services are healthy when `/api/health` returns `"status": "ok"`.

Stop: `docker compose down`. Stop and delete all stored data: `docker compose down -v`.

### Working on the web app

Requirements: Node.js 22+. The backend runs in Docker, the web app runs on Vite with instant reload:

```bash
docker compose up -d gateway   # starts the gateway and everything it needs
cd services/web
npm install
npm run dev                    # http://localhost:5173, /api is forwarded to the gateway
```

React + TypeScript + Tailwind CSS. `npm run build` type-checks the code and builds `dist/`.

## Services

| Service | Folder | Role |
|---|---|---|
| web | `services/web/` | React + TypeScript + Tailwind, nginx on :3000 (forwards `/api` to the gateway). Pages: Overview, Search, Resumes (list and card), Upload (drag and drop), Market radar |
| gateway | `services/gateway/` | FastAPI on :8000, the single API entry point; search requests are proxied to `search` |
| ingest | `services/ingest/` | Background worker: file -> text (Tesseract OCR `eng+rus` for scans and images, 25 s limit, `ocr_used` flag) -> language -> anonymization -> chunks. 3 attempts, then the queue `ingest:dlq` |
| search | `services/search/` | In-memory index (reloaded when the set of ready resumes changes), rankers `keyword`, `bm25`, `encoder`, `hybrid`, `ltr`, one card per person (`person_key`) |
| postgres / minio / redis | `infra/` | Metadata and market tables / original files / job queue |

Shared preprocessing code lives in `packages/hr_core/` and is used by ingest, search and the offline scripts.
`configs/serving.json` sets the demo: ranker `ltr`, encoder `v2`, `hybrid_alpha` 0.5.

## Offline pipelines

Run from the repo root. Python 3.12; `pip install ./packages/hr_core` (plus the folder's `requirements.txt` where there is one).
Most scripts read resumes through the running gateway on `127.0.0.1:8000`.

| What | Command | Details |
|---|---|---|
| Import Telegram resumes | see `offline/bootstrap/README.md` (runs in the ingest container) | [offline/bootstrap](offline/bootstrap/README.md) |
| Market radar (clean, parse, role models, aggregate, forecast, external open data, load into Postgres) | `python offline/market/run_pipeline.py` | [offline/market](offline/market/README.md) |
| Collect vacancy posts (needs Telegram keys in `.env`) | `python offline/market/collect_telegram.py` | same |
| Train the encoder (PyTorch) | `python offline/train/train_encoder.py --version v2 --dropout --epochs 40` | [offline/train](offline/train/README.md) |
| Build the vector index | `python offline/build_index/build_index.py --version v2` | same |
| Baselines and service on human labels | `python offline/eval/evaluate_baselines.py`, `python offline/eval/evaluate_service.py --split test --write` | [offline/eval](offline/eval/README.md) |
| Learning-to-rank (CV, writes `models/ltr/weights.json`) | `python offline/eval/train_ltr.py` | same |
| Name-swap fairness test | `python offline/eval/fairness_name_swap.py` | same |
| Labeling (vacancies, packs, merge) | `tools/labeling/select_vacancies.py`, `build_pack.py`, `merge_labels.py` | [tools/labeling](tools/labeling/README.md) |

Notebooks `notebooks/01..04` only read saved results ([notebooks](notebooks/README.md)).

## Where the results live

- `reports/experiments/` - one report per experiment (`.md` and `.json`): `search-eval`, `search-ltr`, `fairness-name-swap`,
  `encoder-v1`, `encoder-v2`, `market-cleaning`, `market-role-parser`, `market-forecast`, `market-external`.
- `reports/leaderboard.csv` - one row per ranker and evaluation setup.
- Models are in `models/` (encoder `v1`, `v1-cross`, `v1-nodrop`, `v2`, `v2-rank`; `ltr/weights.json`), mounted read-only into `search`.

## Repository layout

```
configs/               serving.json (ranker, encoder version), skills.json
docs/                  design doc, architecture, API contract
infra/                 Postgres schema, MinIO bucket setup
packages/hr_core/      shared preprocessing library
services/              gateway, ingest, search, web
offline/               bootstrap, train, build_index, eval, market (radar)
tools/labeling/        relevance labeling: packs for labelers, merge, qrels
notebooks/             analysis of saved results
reports/               experiments/ (reports), leaderboard.csv
```

## Privacy and rules for the team

- Never in git: `.env`, `*.session`, `resumes_pdfs/`, `data/` (raw posts, labeling packs, labels), `models/`, `indexes/`. `.gitignore` covers them.
- Resumes are stored only anonymized (names, e-mails, phones, links removed before saving); originals live in the closed MinIO bucket `raw-pii`.
  Vacancy posts have contacts removed at collection and the market tables keep no post text.
- Labeling packs contain anonymized resumes: send them only to labelers, not to public chats; labels and qrels hold only ids and grades.
- Notebooks must not show personal data in their outputs.
- Every experiment gets a report in `reports/experiments/`; no report means the experiment did not happen.
- Limits: no authentication (local demo); search covers English resumes only.

## Reused components

Disclosed as required by the course: Tesseract OCR, PyMuPDF, PostgreSQL, MinIO, Redis, nginx, FastAPI; the MiniLM embedding model
(fastembed) only to build the labeling pool and as a reference baseline in the evaluation, not in the service.
The encoder, BM25, learning-to-rank and role models are our own. The web app is built with the help of an AI assistant (Claude).
