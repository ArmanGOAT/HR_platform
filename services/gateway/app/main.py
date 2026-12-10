"""Gateway — the single entry point of the HR platform API (contract: docs/API.md).

Endpoints: health, upload, get/list/delete resumes, stats, search and rankers (proxied to the search service), feedback.
The handlers are plain `def` functions: FastAPI runs them in a thread pool, so the blocking
calls to Postgres, MinIO and Redis do not stop other requests.
"""
import re

import httpx
import psycopg
import redis
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, File, Form, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import db, jobs, storage
from app.config import settings
from app.files import CONTENT_TYPES, FileRejected, check_file, sha256_hex
from app.schemas import ApiErrorBody, FeedbackIn, Health, ResumeDetail, ResumeList, UploadItem, UploadResponse

VERSION = "0.2.0"
app = FastAPI(title="HR Platform Gateway", version=VERSION)

RESUME_ID = re.compile(r"^[0-9a-f]{64}$")  # sha256 in hex
STATUSES = {"queued", "processing", "ready", "failed"}


# ---------- errors: every failure answers {"error": {"code", "message"}} ----------

class ApiError(Exception):
    def __init__(self, http_status: int, code: str, message: str):
        super().__init__(message)
        self.http_status = http_status
        self.code = code
        self.message = message


def _error(http_status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=http_status, content={"error": {"code": code, "message": message}})


@app.exception_handler(ApiError)
async def handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
    return _error(exc.http_status, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's own format is {"detail": [...]}; turn it into ours."""
    first = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(part) for part in first.get("loc", []))
    return _error(400, "bad_request", f"{where}: {first.get('msg', 'invalid request')}")


@app.exception_handler(psycopg.OperationalError)
async def handle_db_down(_: Request, __: psycopg.OperationalError) -> JSONResponse:
    return _error(503, "db_unavailable", "The database is not available. Try again later.")


# ---------- health ----------

def _probe(check) -> str:
    """Runs one dependency check; health must never crash because a dependency is down."""
    try:
        check()
        return "ok"
    except Exception as exc:
        return f"error: {type(exc).__name__}"


def _search_check() -> None:
    httpx.get(f"{settings.search_url}/health", timeout=2).raise_for_status()


@app.get("/api/health", response_model=Health)
def health() -> Health:
    services = {
        "db": _probe(db.check),
        "storage": _probe(storage.check),
        "queue": _probe(jobs.check),
        "search": _probe(_search_check),
    }
    status = "ok" if all(v == "ok" for v in services.values()) else "degraded"
    return Health(status=status, version=VERSION, services=services)


# ---------- upload ----------

@app.post("/api/resumes", status_code=202, response_model=UploadResponse, response_model_exclude_none=True)
def upload_resumes(files: list[UploadFile] = File(...), consent: bool = Form(False)) -> UploadResponse:
    """Accepts 1-20 files. Each file gets its own result, in the same order as the files."""
    if not consent:
        raise ApiError(400, "consent_required", "Consent to processing is required to upload a resume.")
    if len(files) > settings.max_files_per_request:
        raise ApiError(400, "too_many_files", f"At most {settings.max_files_per_request} files per request.")

    items: list[UploadItem] = []
    rejections: list[FileRejected] = []
    for upload in files:
        try:
            items.append(_accept_one(upload))
        except FileRejected as exc:
            rejections.append(exc)
            items.append(UploadItem(error=ApiErrorBody(code=exc.code, message=exc.message)))

    # Nothing was accepted: answer with a real error status instead of 202.
    if len(rejections) == len(items):
        first = rejections[0]
        raise ApiError(first.http_status, first.code, first.message)
    return UploadResponse(items=items)


def _accept_one(upload: UploadFile) -> UploadItem:
    """Check -> hash -> MinIO -> Postgres -> queue. The order matters, see the comments below."""
    # Read at most one byte past the limit: enough to know the file is too big without loading all of it.
    data = upload.file.read(settings.max_file_bytes + 1)
    kind = check_file(upload.filename, data, settings.max_file_bytes)
    resume_id = sha256_hex(data)

    with db.connect() as conn:
        existing = db.get_resume(conn, resume_id)
        if existing is None:
            # 1) the file first: when the worker gets the job, the file must already be in MinIO
            try:
                storage.put_original(resume_id, data, CONTENT_TYPES[kind])
            except (BotoCoreError, ClientError):
                raise ApiError(503, "storage_unavailable", "File storage is not available. Try again later.")
            # 2) then the row (False if another request inserted the same file a moment ago)
            created = db.insert_resume(conn, resume_id, source="upload", consent=True)
            needs_job = created
        else:
            created = False
            needs_job = db.requeue_failed(conn, resume_id)  # re-uploading a failed resume retries it
        conn.commit()  # commit before queuing: the worker must find the row when it takes the job
        status = "queued" if needs_job else (existing or db.get_resume(conn, resume_id))["status"]

    # 3) the job last
    if needs_job:
        try:
            jobs.enqueue_ingest(resume_id)
        except redis.RedisError:
            # Without a job the resume would wait forever; mark it failed so a re-upload retries it.
            with db.connect() as conn:
                db.mark_failed(conn, resume_id, "queue_unavailable")
            raise ApiError(503, "queue_unavailable", "The processing queue is not available. Upload the file again later.")

    return UploadItem(id=resume_id, status=status, duplicate=not created)


# ---------- read ----------

@app.get("/api/resumes/{resume_id}", response_model=ResumeDetail)
def get_resume(resume_id: str) -> ResumeDetail:
    if not RESUME_ID.match(resume_id):
        raise ApiError(400, "bad_request", "A resume id is 64 lowercase hex characters.")
    with db.connect() as conn:
        row = db.get_resume(conn, resume_id)
        if row is None:
            raise ApiError(404, "not_found", "No resume with this id.")
        chunks = db.get_chunks(conn, resume_id)
    return ResumeDetail(**row, text="\n\n".join(c["text"] for c in chunks), chunks=chunks)


@app.get("/api/resumes", response_model=ResumeList)
def list_resumes(
    status: str | None = None,
    language: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> ResumeList:
    if status is not None and status not in STATUSES:
        raise ApiError(400, "bad_request", f"status must be one of: {', '.join(sorted(STATUSES))}.")
    with db.connect() as conn:
        total, rows = db.list_resumes(conn, status, language, limit, offset)
    return ResumeList(total=total, items=rows)


@app.delete("/api/resumes/{resume_id}", status_code=204)
def delete_resume(resume_id: str) -> Response:
    """Row first (chunks cascade), then the file. The search service reloads its index on its own."""
    if not RESUME_ID.match(resume_id):
        raise ApiError(400, "bad_request", "A resume id is 64 lowercase hex characters.")
    with db.connect() as conn:
        if not db.delete_resume(conn, resume_id):
            raise ApiError(404, "not_found", "No resume with this id.")
    try:
        storage.delete_original(resume_id)
    except (BotoCoreError, ClientError):
        raise ApiError(503, "storage_unavailable", "The resume was deleted, but its original file was not. Try again later.")
    return Response(status_code=204)


# ---------- stats ----------

@app.get("/api/stats")
def stats() -> dict:
    with db.connect() as conn:
        return {"resumes": db.stats(conn)}


# ---------- search: the gateway only forwards to the search service ----------

def _ask_search(method: str, path: str, **kwargs) -> JSONResponse:
    """Calls the search service and returns its answer with its status code (400 stays 400)."""
    try:
        answer = httpx.request(method, f"{settings.search_url}{path}", timeout=30, **kwargs)
        return JSONResponse(status_code=answer.status_code, content=answer.json())
    except (httpx.HTTPError, ValueError):
        raise ApiError(503, "search_unavailable", "The search service is not available. Try again later.")


@app.get("/api/rankers")
def rankers() -> JSONResponse:
    return _ask_search("GET", "/rankers")


@app.post("/api/search")
def search(body: dict) -> JSONResponse:
    # The search service checks the fields itself; here we only pass the body on.
    return _ask_search("POST", "/search", json=body)


# ---------- feedback ----------

@app.post("/api/feedback", status_code=201)
def feedback(body: FeedbackIn) -> dict:
    with db.connect() as conn:
        feedback_id = db.save_feedback(conn, body.search_id, body.resume_id, body.label)
    return {"id": f"fb_{feedback_id}"}


# ---------- market radar: reads what the offline pipeline has already computed ----------

ROLES = {"Backend": "backend", "Frontend": "frontend", "Fullstack": "fullstack", "Mobile": "mobile",
         "Data/ML": "data", "DevOps": "devops", "QA": "qa", "Design": "design", "PM/BA": "pm", "Other": "other"}
SKILL_ORDER = {"demand": "demand DESC", "growth": "growth DESC NULLS LAST", "gap": "gap_index DESC NULLS LAST"}


def _market_ready(conn) -> dict:
    """Returns market_meta, or answers 503 market_not_ready while the tables are empty."""
    meta = db.market_meta(conn)
    if not meta or db.latest_year(conn) is None:
        raise ApiError(503, "market_not_ready", "The market data has not been computed yet.")
    return meta


def _forecast(row: dict | None) -> dict | None:
    if row is None:
        return None
    return {k: row[k] for k in ("year", "share", "low", "high", "model", "version", "backtest_mae")}


def _yearly(rows: list[dict]) -> list[dict]:
    return [{"year": r["year"], "demand": r["demand"], "share": r["share"]} for r in rows]


@app.get("/api/market/overview")
def market_overview() -> dict:
    with db.connect() as conn:
        meta = _market_ready(conn)
        year = db.latest_year(conn)  # the latest quarter is partial, so the overview uses the latest year
        _, rising = db.period_rows(conn, "skill", year, "growth DESC NULLS LAST", 10, 5)
        _, falling = db.period_rows(conn, "skill", year, "growth ASC NULLS LAST", 10, 5)
        _, shortage = db.period_rows(conn, "skill", year, "gap_index DESC NULLS LAST", 10, 5)
        levels, remote_share = db.level_and_remote(conn, year)
        skill_fc = db.forecasts(conn, "skill")[:5]
        role_fc = db.forecasts(conn, "role")[:3]
        resumes = db.resume_dates(conn)

    sources = []
    for key, value in meta.items():  # source_<id> / external_<id> = "items|from|to"
        prefix, _, source_id = key.partition("_")
        if prefix in ("source", "external"):
            items, first, last = value.split("|")
            # vacancies come from Telegram; external open data (weather, World Bank, ...) is only context
            kind, side = ("telegram", "demand") if prefix == "source" else ("open data", "context")
            sources.append({"id": source_id, "kind": kind, "side": side,
                            "items": int(items), "from": first, "to": last})
    if resumes["n"]:
        sources.append({"id": "resumes", "kind": "platform", "side": "supply", "items": resumes["n"],
                        "from": resumes["first"].strftime("%Y-%m"), "to": resumes["last"].strftime("%Y-%m")})

    def with_range(row: dict) -> dict:
        return {"share": row["share"], "low": row["low"], "high": row["high"], "share_now": row["share_now"]}

    forecast = None
    if skill_fc or role_fc:
        forecast = {
            "year": (skill_fc or role_fc)[0]["year"],
            "rising_roles": [{"role": ROLES.get(r["name"], r["name"].lower()), **with_range(r)} for r in role_fc],
            "rising_skills": [{"skill": r["name"], **with_range(r)} for r in skill_fc],
        }
    return {
        "updated_at": meta.get("updated_at"),
        "quarter": str(year),  # the period: the latest year (growth = year over year)
        "sources": sources,
        "rising": [{"skill": r["name"], "growth": r["growth"], "demand": r["demand"]} for r in rising if (r["growth"] or 0) > 0],
        "falling": [{"skill": r["name"], "growth": r["growth"], "demand": r["demand"]} for r in falling if (r["growth"] or 0) < 0],
        "shortage": [{"skill": r["name"], "gap_index": r["gap_index"], "demand": r["demand"], "supply": r["supply"]}
                     for r in shortage if r["gap_index"] is not None],
        "levels": levels,
        "remote_share": remote_share,
        "forecast": forecast,
    }


@app.get("/api/market/skills")
def market_skills(
    sort: str = "demand",
    quarter: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    min_count: int = Query(10, ge=1),
) -> dict:
    if sort not in SKILL_ORDER:
        raise ApiError(400, "bad_request", f"sort must be one of: {', '.join(SKILL_ORDER)}.")
    with db.connect() as conn:
        _market_ready(conn)
        # default period = the latest year (the latest quarter is partial); quarter=2026-Q3 asks for one quarter
        period = quarter or db.latest_year(conn)
        total, rows = db.period_rows(conn, "skill", period, SKILL_ORDER[sort], min_count, limit)
    # demand_share and supply_share are extra fields (not in the first API.md draft); the rest follows API.md
    items = [{"skill": r["name"], "demand": r["demand"], "supply": r["supply"], "gap_index": r["gap_index"],
              "growth": r["growth"], "demand_share": r["share"], "supply_share": r["supply_share"]} for r in rows]
    return {"quarter": str(period), "total": total, "items": items}


@app.get("/api/market/skills/{skill}")
def market_skill(skill: str) -> dict:
    with db.connect() as conn:
        meta = _market_ready(conn)
        yearly = db.yearly_rows(conn, "skill", skill)
        if not yearly:
            raise ApiError(404, "not_found", "Unknown or too rare skill.")
        series = db.quarterly_series(conn, skill)
        forecast = db.forecasts(conn, "skill", skill)
        levels, remote_share = db.level_and_remote(conn, db.latest_year(conn), skill)
        neighbors = db.neighbors(conn, skill)
    model, _, version = meta.get("parser", "").partition(" ")  # stored as "vacancy-parser <version>"
    return {
        "skill": skill,
        "series": series,
        "yearly": _yearly(yearly),
        "forecast": _forecast(forecast[0] if forecast else None),
        "levels": levels,
        "remote_share": remote_share,
        "neighbors": neighbors,
        "parser": {"model": model, "version": version},
    }


@app.get("/api/market/roles")
def market_roles() -> dict:
    with db.connect() as conn:
        meta = _market_ready(conn)
        yearly = db.yearly_rows(conn, "role")
        forecast = {f["name"]: f for f in db.forecasts(conn, "role")}
    by_role: dict[str, list[dict]] = {}
    for row in yearly:
        by_role.setdefault(row["name"], []).append(row)
    items = []
    for name, rows in by_role.items():
        last = rows[-1]  # rows are ordered by year: the latest year of the data
        items.append({"role": ROLES.get(name, name.lower()), "demand": last["demand"], "share": last["share"],
                      "growth": last["growth"], "yearly": _yearly(rows), "forecast": _forecast(forecast.get(name))})
    items.sort(key=lambda r: -r["demand"])
    return {"updated_at": meta.get("updated_at"), "items": items}
