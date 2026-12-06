"""Postgres access for the gateway: create, read and list resumes (tables: infra/postgres/init.sql)."""
import psycopg
from psycopg.rows import dict_row

from app.config import settings

# Columns the API returns. consent and person_key stay internal.
RESUME_COLUMNS = (
    "id, source, status, error, language, supported, ocr_used, pages, "
    "title, skills, experience_years, uploaded_at, processed_at"
)


def connect() -> psycopg.Connection:
    """One short connection per request; `with connect() as conn` commits on success and rolls back on error."""
    return psycopg.connect(settings.postgres_dsn, row_factory=dict_row, connect_timeout=5)


def insert_resume(conn: psycopg.Connection, resume_id: str, source: str, consent: bool) -> bool:
    """Creates a resume with status 'queued'. Returns False if a resume with this id already exists.

    ON CONFLICT DO NOTHING makes this safe even when two requests upload the same file at the same moment.
    """
    cur = conn.execute(
        "INSERT INTO resumes (id, source, consent) VALUES (%s, %s, %s) ON CONFLICT (id) DO NOTHING",
        (resume_id, source, consent),
    )
    return cur.rowcount == 1


def requeue_failed(conn: psycopg.Connection, resume_id: str) -> bool:
    """Moves a failed resume back to 'queued' so it is processed again. Returns True if it was failed."""
    cur = conn.execute(
        "UPDATE resumes SET status = 'queued', error = NULL WHERE id = %s AND status = 'failed'",
        (resume_id,),
    )
    return cur.rowcount == 1


def mark_failed(conn: psycopg.Connection, resume_id: str, error: str) -> None:
    conn.execute("UPDATE resumes SET status = 'failed', error = %s WHERE id = %s", (error, resume_id))


def get_resume(conn: psycopg.Connection, resume_id: str) -> dict | None:
    return conn.execute(f"SELECT {RESUME_COLUMNS} FROM resumes WHERE id = %s", (resume_id,)).fetchone()


def get_chunks(conn: psycopg.Connection, resume_id: str) -> list[dict]:
    return conn.execute(
        "SELECT id, section, text FROM chunks WHERE resume_id = %s ORDER BY position",
        (resume_id,),
    ).fetchall()


def list_resumes(
    conn: psycopg.Connection, status: str | None, language: str | None, limit: int, offset: int
) -> tuple[int, list[dict]]:
    """Returns (total matching, one page of resumes), newest first."""
    where, params = [], []
    if status:
        where.append("status = %s")
        params.append(status)
    if language:
        where.append("language = %s")
        params.append(language)
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    total = conn.execute(f"SELECT count(*) AS n FROM resumes {where_sql}", params).fetchone()["n"]
    rows = conn.execute(
        f"SELECT {RESUME_COLUMNS} FROM resumes {where_sql} ORDER BY uploaded_at DESC LIMIT %s OFFSET %s",
        [*params, limit, offset],
    ).fetchall()
    return total, rows


def check() -> None:
    with psycopg.connect(settings.postgres_dsn, connect_timeout=2) as conn:
        conn.execute("SELECT 1")
