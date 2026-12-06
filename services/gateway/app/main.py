"""Gateway — the single entry point of the HR platform API (contract: docs/API.md).

Endpoints so far: health, upload resumes, get one resume, list resumes.
The handlers are plain `def` functions: FastAPI runs them in a thread pool, so the blocking
calls to Postgres, MinIO and Redis do not stop other requests.
"""
import re

import httpx
import psycopg
import redis
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, File, Form, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import db, jobs, storage
from app.config import settings
from app.files import CONTENT_TYPES, FileRejected, check_file, sha256_hex
from app.schemas import ApiErrorBody, Health, ResumeDetail, ResumeList, UploadItem, UploadResponse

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
