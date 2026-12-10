# HR Platform — API contract (v1, matches the gateway 0.2.0)

This is the contract between the **web app** (`services/web`) and the **gateway** service.
The web app talks only to the gateway; the gateway talks to Postgres, MinIO, the ingest
queue and the search service. Any change here must be agreed by both sides.

- Base path: `/api`
- Format: JSON (`Content-Type: application/json`), except file upload (`multipart/form-data`)
- Time: ISO 8601 strings in UTC, e.g. `2026-11-12T10:15:00Z`
- IDs: a resume id is the **SHA-256 hex of the uploaded file**. The same file uploaded twice
  gets the same id, so duplicates are detected for free.
- Personal data: the API never returns original file names, names, phones, e-mails or links.
  `text` and chunk texts are **already anonymized** by the ingest service.

## Errors

Every non-2xx response has this body:

```json
{ "error": { "code": "unsupported_file_type", "message": "Only PDF, DOCX, PNG and JPG are accepted." } }
```

| HTTP | `code` examples |
|---|---|
| 400 | `bad_request` (also invalid query parameters, ids and feedback bodies), `empty_query`, `unknown_ranker`, `consent_required`, `too_many_files`, `empty_file` |
| 404 | `not_found` |
| 413 | `file_too_large` |
| 415 | `unsupported_file_type` |
| 503 | `search_unavailable`, `storage_unavailable`, `queue_unavailable`, `db_unavailable`, `market_not_ready` |

Exception: `POST /api/search` is forwarded to the search service together with its status code. The service's own errors
(`unknown_ranker`, `empty_query`) use the format above, but a request that breaks the schema (for example `"query": ""`,
`top_k` outside 1..200, a missing `query`) gets FastAPI's own body `{"detail": [...]}` (HTTP 422).

## Types

```ts
type ResumeStatus = "queued" | "processing" | "ready" | "failed";
type Language = "en" | "ru" | "uz" | "unknown";
type Section = "summary" | "experience" | "project" | "education" | "skills" | "other";

interface Resume {
  id: string;                       // sha256 hex (64 chars)
  source: "upload" | "telegram";
  status: ResumeStatus;
  error: string | null;             // set when status = "failed"
  language: Language | null;        // null until processed
  supported: boolean;               // MVP: only "en" is searchable
  ocr_used: boolean | null;         // true if text came from OCR (scan / photo)
  pages: number | null;
  title: string | null;             // detected headline, e.g. "Junior Data Scientist"
  skills: string[];                 // normalized skills, e.g. ["Python", "SQL"]
  experience_years: number | null;
  uploaded_at: string;              // for Telegram resumes: the post date
  processed_at: string | null;      // null until ingest has finished
}

interface Chunk {
  id: string;                       // "<resume_id>:<n>"
  section: Section;
  text: string;                     // anonymized
}

interface ResumeDetail extends Resume {
  text: string;                     // full anonymized text
  chunks: Chunk[];
}
```

## Endpoints

### `GET /api/health`

```json
{
  "status": "ok",
  "version": "0.2.0",
  "services": { "db": "ok", "storage": "ok", "queue": "ok", "search": "ok" }
}
```

`status` is `"degraded"` if any service is not `"ok"`.

### `GET /api/stats`

```json
{
  "resumes": {
    "total": 1962,
    "by_status": { "failed": 16, "ready": 1943, "queued": 3 },
    "by_language": { "uz": 107, "en": 1158, "unknown": 24, "ru": 673 }
  }
}
```

Only statuses and languages that exist are listed. The numbers are from the running demo.

### `GET /api/rankers`

Lists the ranking models the search service can use. A ranker whose files are missing (`encoder` and `hybrid` without
encoder weights, `ltr` without `models/ltr/weights.json`) is not listed. `default` is `ranker` in `configs/serving.json`.

```json
{
  "default": "ltr",
  "items": [
    { "id": "keyword", "name": "Keyword match (baseline)", "version": "0.1.0", "description": "..." },
    { "id": "bm25", "name": "BM25 over chunks", "version": "0.1.0", "description": "..." },
    { "id": "encoder", "name": "Own encoder (semantic)", "version": "v2", "description": "..." },
    { "id": "hybrid", "name": "Hybrid (BM25 + encoder)", "version": "v2", "description": "..." },
    { "id": "ltr", "name": "Learning to rank (pairwise)", "version": "v1", "description": "..." }
  ]
}
```

`version` of `encoder` and `hybrid` is the `encoder_version` of `serving.json`.

### `POST /api/resumes` — upload

`multipart/form-data` with two fields:

| Field | Required | Meaning |
|---|---|---|
| `files` | yes, 1–20 | the resume files |
| `consent` | yes, `true` | the candidate agrees to processing; without it → `400 consent_required` |

Accepted: `.pdf`, `.docx`, `.png`, `.jpg`, `.jpeg`, max **10 MB per file**. The type is checked
by the file **content** (its first bytes), not only by the name: a `.txt` renamed to `.pdf` is rejected.

Response `202 Accepted`, one item per file, in the **same order** as the files. A file that
cannot be accepted gets an `error` instead of an `id`; the other files are still accepted:

```json
{
  "items": [
    { "id": "9f2c…", "status": "queued", "duplicate": false },
    { "id": "41ab…", "status": "ready",  "duplicate": true },
    { "error": { "code": "unsupported_file_type", "message": "Only PDF, DOCX, PNG and JPG files are accepted." } }
  ]
}
```

If **no** file is accepted, the response is the error of the first file (`413` or `415`) instead of `202`.

What the gateway does for each file, in this order:
1. checks size and type, computes the SHA-256 id;
2. stores the original in MinIO, bucket `raw-pii`, key = id (the original file name is not kept);
3. creates the Postgres row with status `queued`;
4. puts an ingest job in the Redis queue.

Duplicates: the same file again returns the existing id and status with `"duplicate": true`.
If that resume had `failed`, it is queued again — re-uploading is the way to retry.

Processing is asynchronous: the client polls `GET /api/resumes/{id}`.

### `GET /api/resumes`

Query: `status`, `language`, `limit` (default 50, max 200), `offset`.

```json
{ "total": 1240, "items": [ /* Resume */ ] }
```

Sorted by `uploaded_at` descending.

### `GET /api/resumes/{id}`

Returns `ResumeDetail`. While the resume is `queued`/`processing`, `text` is `""` and
`chunks` is `[]`. Recommended polling interval for the client: 2 s.

### `DELETE /api/resumes/{id}`

Removes the resume from Postgres, MinIO and the search index. `204 No Content`.

### `POST /api/search`

Request:

```json
{
  "query": "Python backend developer, 3+ years, Django, PostgreSQL, Docker",
  "top_k": 50,
  "ranker": "ltr",
  "filters": { "min_experience_years": 2 }
}
```

- `query` — free text or a whole job description (required, 1–20 000 chars)
- `top_k` — 1…200, default 50
- `ranker` — id from `GET /api/rankers`, default = its `default`
- `filters` — optional; only `min_experience_years` exists. Resumes whose experience is unknown (ingest does not extract it yet) pass the filter.
- Unknown `ranker` gives `400 unknown_ranker`; a blank `query` (only spaces) gives `400 empty_query`.

Response:

```json
{
  "search_id": "s_01HF…",
  "ranker": { "id": "ltr", "version": "v1" },
  "took_ms": 37,
  "total_candidates": 610,
  "query_terms": ["python", "django", "postgresql", "docker"],
  "results": [
    {
      "rank": 1,
      "resume_id": "9f2c…",
      "score": 7.42,
      "title": "Backend Developer",
      "skills": ["Python", "Django", "PostgreSQL", "Docker", "Redis"],
      "experience_years": 4,
      "matched_terms": ["python", "django", "postgresql", "docker"],
      "missing_terms": [],
      "highlights": [
        {
          "chunk_id": "9f2c…:2",
          "section": "experience",
          "text": "Built REST APIs in Python/Django, migrated the database to PostgreSQL …",
          "spans": [[17, 23], [24, 30], [62, 72]]
        }
      ],
      "evidence": null
    }
  ]
}
```

- `score` — higher is better; its scale depends on the ranker, so the client only compares
  scores **within one response**.
- One card per person: resumes with the same `person_key` are collapsed, the best one stays.
- `total_candidates` is the number of resumes that got a score before the cut to `top_k` and before the person dedup.
- `title` and `experience_years` are `null` for most resumes.
- `query_terms` are the skills found in the query (lower case); `matched_terms` / `missing_terms` are the query skills
  that the resume lists / does not list, in canonical spelling (`Python`).
- Searches are not logged and the query text is never stored; `search_id` only ties feedback to a response.
- `highlights[].spans` — `[start, end)` character offsets inside `highlights[].text` to highlight.
- `evidence` — always `null` at present; reserved for a future model that explains each requirement
  of the job description (not built):

```json
"evidence": [
  { "requirement": "3+ years of Python", "chunk_id": "9f2c…:2",
    "text": "Built REST APIs in Python/Django …", "similarity": 0.83 }
]
```

Only resumes with `status = "ready"` and `supported = true` (English) are searched. The index is reloaded about every 30 s when the set of ready resumes changes, so a new upload appears in search with that delay.

### `POST /api/feedback`

HR marks a search result. These labels feed the offline evaluation set.

```json
{ "search_id": "s_01HF…", "resume_id": "9f2c…", "label": "relevant" }
```

`label` is `"relevant"` or `"not_relevant"`; `search_id` is 1-64 characters, `resume_id` 64 hex characters, otherwise `400 bad_request`. Sending again for the same
(`search_id`, `resume_id`) replaces the label. Response `201`: `{ "id": "fb_<number>" }`. Stored in the table `feedback`; the vacancy text is not stored.

## Market radar

Demand and supply of skills in the Uzbek IT job market. Why and how it is measured:
[DESIGN_DOC.md, part III](DESIGN_DOC.md); how the numbers are built: [ARCHITECTURE.md, 9.5](ARCHITECTURE.md).

The gateway only **reads** aggregates that the offline pipeline has already computed, so these calls are fast.
Until the first pipeline run, every market endpoint answers `503 market_not_ready`.
The period is the **latest year**: the latest quarter is partial, so `quarter` in the overview is a year label (`"2026"`) and `growth` is year over year.

Terms used below (after removing duplicate posts):

| Field | Meaning |
|---|---|
| `demand` | number of vacancies that ask for the skill or role in the period |
| `supply` | number of resumes with the skill, one per person |
| `gap_index` | share of vacancies with the skill ÷ share of resumes with the skill; above 1 = fewer candidates than demand |
| `growth` | change of the share of vacancies vs the same period a year earlier (`0.25` = +25 %) |
| `share` | share of all vacancies of the year that ask for the skill or role (`0.11` = 11 %) |
| `forecast` | expected `share` for the next year with an 80 % interval; assumes the trend continues |

Skills mentioned fewer than `min_count` times (default 10) are not returned: such numbers are noise.
Numbers in the examples are illustrative; the real ones come from the live API.

A role is a profession: `backend`, `frontend`, `fullstack`, `mobile`, `data`, `devops`, `qa`, `design`, `pm`, `other`.
Roles have demand and a forecast only: resumes have no role,
so `supply` and `gap_index` exist for skills only.

```ts
interface Forecast {
  year: number;            // the forecast year, e.g. 2027
  share: number;           // expected share of vacancies
  low: number;             // 80 % interval, lower bound
  high: number;            // 80 % interval, upper bound
  model: string;           // the model chosen on 2024-2025; at present "naive"
  version: string;         // "v1"
  backtest_mae: number;    // mean error of the share on the final check, the 2026 forecast (0.012 = 1.2 percentage points)
}
```

`forecast` is `null` when the series is too short or too rare (fewer than 20 vacancies in any of the last three years).
The forecast is only one year ahead.

### `GET /api/market/overview`

```json
{
  "updated_at": "2026-12-06T10:00:00Z",
  "quarter": "2026-Q4",
  "sources": [
    { "id": "uzdev_jobs", "kind": "telegram", "side": "demand", "items": 5941, "from": "2018-07", "to": "2026-12" },
    { "id": "itmarket_uz", "kind": "telegram", "side": "demand", "items": 1209, "from": "2021-10", "to": "2026-11" },
    { "id": "world_bank", "kind": "open data", "side": "context", "items": 48, "from": "2015", "to": "2026" },
    { "id": "resumes", "kind": "platform", "side": "supply", "items": 1943, "from": "2021-10", "to": "2026-11" }
  ],
  "rising":   [ { "skill": "Go", "growth": 0.42, "demand": 38 } ],
  "falling":  [ { "skill": "PHP", "growth": -0.31, "demand": 21 } ],
  "shortage": [ { "skill": "Kubernetes", "gap_index": 3.1, "demand": 40, "supply": 6 } ],
  "levels":   { "intern": 0.08, "junior": 0.31, "middle": 0.42, "senior": 0.16, "lead": 0.03 },
  "remote_share": 0.27,
  "forecast": {
    "year": 2027,
    "rising_roles": [ { "role": "data", "share": 0.12, "low": 0.10, "high": 0.15, "share_now": 0.11 } ],
    "rising_skills": [ { "skill": "Go", "share": 0.06, "low": 0.04, "high": 0.08, "share_now": 0.05 } ]
  }
}
```

`sources` also lists the other open-data series (`cbu`, `github`, `open_meteo`, `stackexchange`), all with `kind: "open data"` and `side: "context"`; `items` is the number of Telegram posts after cleaning, of resumes, or of data rows.
`forecast.rising_*` lists the roles and skills whose forecast share is the highest above the current one (`share_now`).
`forecast` is `null` until the forecast step has run.

### `GET /api/market/skills`

Query: `sort` = `demand` | `growth` | `gap` (default `demand`; another value gives `400 bad_request`), `quarter` (default: the latest year, e.g. `"2026"`; a single quarter is `2026-Q3`),
`limit` (default 50, max 200), `min_count` (default 10).

```json
{
  "quarter": "2026-Q4",
  "total": 120,
  "items": [
    { "skill": "Python", "demand": 64, "supply": 210, "gap_index": 0.8, "growth": 0.05,
      "demand_share": 0.21, "supply_share": 0.26 }
  ]
}
```

`demand_share` and `supply_share` are the shares of all vacancies / all resumes of the period. `growth` and `gap_index`
can be `null` (too few vacancies a year earlier; fewer than 3 resumes with the skill).

### `GET /api/market/skills/{skill}`

`skill` is the normalized name, e.g. `Python`, `Node.js`. Unknown or too rare skill → `404 not_found`.

```json
{
  "skill": "Python",
  "series": [
    { "quarter": "2025-Q4", "demand": 58, "supply": 190 },
    { "quarter": "2026-Q4", "demand": 64, "supply": 210 }
  ],
  "yearly": [
    { "year": 2025, "demand": 230, "share": 0.21 },
    { "year": 2026, "demand": 252, "share": 0.22 }
  ],
  "forecast": { "year": 2027, "share": 0.23, "low": 0.20, "high": 0.26,
                "model": "naive", "version": "v1", "backtest_mae": 0.012 },
  "levels": { "junior": 0.35, "middle": 0.45, "senior": 0.20 },
  "remote_share": 0.31,
  "neighbors": [ { "skill": "Django", "similarity": 0.81 }, { "skill": "FastAPI", "similarity": 0.77 } ],
  "parser": { "model": "vacancy-parser", "version": "c_numpy_mlp" }
}
```

`series` is quarterly (demand and supply), `yearly` is the share of vacancies by year; the chart draws
`yearly` as a line and `forecast` as a dashed point with its interval.
The first year (2018, from July) and the latest year (up to the collection date) are incomplete:
compare their `share` with other years, not their `demand`.

`neighbors` are skills that appear in similar vacancies (cosine of PPMI co-occurrence rows, latest full year; not learned embeddings),
used for "what can replace a rare requirement".

### `GET /api/market/roles`

All roles with their yearly shares and forecast. There are about ten roles, so the series come in one response.

```json
{
  "updated_at": "2026-12-06T10:00:00Z",
  "items": [
    {
      "role": "data",
      "demand": 118,
      "share": 0.11,
      "growth": 0.22,
      "yearly": [
        { "year": 2025, "demand": 96, "share": 0.09 },
        { "year": 2026, "demand": 118, "share": 0.11 }
      ],
      "forecast": { "year": 2027, "share": 0.12, "low": 0.10, "high": 0.15,
                    "model": "naive", "version": "v1", "backtest_mae": 0.012 }
    }
  ]
}
```

`demand`, `share` and `growth` are for the latest year in the data; `growth` compares it with the year before.
