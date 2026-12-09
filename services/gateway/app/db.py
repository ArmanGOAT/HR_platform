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


def stats(conn: psycopg.Connection) -> dict:
    """Resume counts for GET /api/stats."""
    by_status = {r["status"]: r["n"] for r in conn.execute("SELECT status, count(*) AS n FROM resumes GROUP BY status")}
    by_language = {r["language"]: r["n"] for r in conn.execute(
        "SELECT coalesce(language, 'unknown') AS language, count(*) AS n FROM resumes GROUP BY 1")}
    return {"total": sum(by_status.values()), "by_status": by_status, "by_language": by_language}


def delete_resume(conn: psycopg.Connection, resume_id: str) -> bool:
    """Deletes the row; its chunks go with it (ON DELETE CASCADE). False if there was no such resume."""
    return conn.execute("DELETE FROM resumes WHERE id = %s", (resume_id,)).rowcount == 1


def save_feedback(conn: psycopg.Connection, search_id: str, resume_id: str, label: str) -> int:
    """One label per (search, resume): a second call replaces the label."""
    row = conn.execute(
        "INSERT INTO feedback (search_id, resume_id, label) VALUES (%s, %s, %s) "
        "ON CONFLICT (search_id, resume_id) DO UPDATE SET label = EXCLUDED.label, created_at = now() "
        "RETURNING id",
        (search_id, resume_id, label),
    ).fetchone()
    return row["id"]


# ---------- market radar: read-only queries over the tables the offline pipeline fills ----------

FORECAST_COLUMNS = "year, share, low, high, model, version, backtest_mae"


def market_meta(conn: psycopg.Connection) -> dict:
    """market_meta as a dict; empty until the pipeline has run."""
    return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM market_meta")}


def latest_quarter(conn: psycopg.Connection) -> str | None:
    return conn.execute("SELECT max(quarter) AS q FROM market_quarterly").fetchone()["q"]


def latest_year(conn: psycopg.Connection) -> int | None:
    return conn.execute("SELECT max(year) AS y FROM market_yearly").fetchone()["y"]


def resume_dates(conn: psycopg.Connection) -> dict:
    return conn.execute(
        "SELECT count(*) AS n, min(uploaded_at) AS first, max(uploaded_at) AS last FROM resumes WHERE status = 'ready'"
    ).fetchone()


def period_rows(conn: psycopg.Connection, kind: str, period, order: str, min_count: int, limit: int):
    """Skills of one period, sorted: a quarter like '2026-Q4' (market_quarterly) or a year like 2026 (market_yearly).
    `order` comes from a fixed list in main.py, never from the user directly."""
    table, column = ("market_quarterly", "quarter") if isinstance(period, str) else ("market_yearly", "year")
    where = f"WHERE kind = %s AND {column} = %s AND demand >= %s"
    quarter = period
    total = conn.execute(f"SELECT count(*) AS n FROM {table} {where}", (kind, quarter, min_count)).fetchone()["n"]
    rows = conn.execute(
        f"SELECT name, demand, share, growth, coalesce(supply, 0) AS supply, supply_share, gap_index "
        f"FROM {table} {where} ORDER BY {order} LIMIT %s",
        (kind, quarter, min_count, limit),
    ).fetchall()
    return total, rows


def yearly_rows(conn: psycopg.Connection, kind: str, name: str | None = None) -> list[dict]:
    """Yearly numbers of one skill/role, or of all of that kind when name is None."""
    return conn.execute(
        "SELECT year, name, demand, share, growth FROM market_yearly "
        "WHERE kind = %s AND (%s::text IS NULL OR name = %s) ORDER BY year",
        (kind, name, name),
    ).fetchall()


def quarterly_series(conn: psycopg.Connection, skill: str) -> list[dict]:
    return conn.execute(
        "SELECT quarter, demand, coalesce(supply, 0) AS supply FROM market_quarterly "
        "WHERE kind = 'skill' AND name = %s ORDER BY quarter",
        (skill,),
    ).fetchall()


def forecasts(conn: psycopg.Connection, kind: str, name: str | None = None) -> list[dict]:
    return conn.execute(
        f"SELECT name, share_now, {FORECAST_COLUMNS} FROM market_forecast "
        "WHERE kind = %s AND (%s::text IS NULL OR name = %s) ORDER BY share - share_now DESC",
        (kind, name, name),
    ).fetchall()


def neighbors(conn: psycopg.Connection, skill: str, limit: int = 8) -> list[dict]:
    return conn.execute(
        "SELECT neighbor AS skill, similarity FROM skill_neighbors WHERE skill = %s "
        "AND year = (SELECT max(year) FROM skill_neighbors) ORDER BY similarity DESC LIMIT %s",
        (skill, limit),
    ).fetchall()


def level_and_remote(conn: psycopg.Connection, year: int, skill: str | None = None) -> tuple[dict, float | None]:
    """Shares of levels and of remote work among the vacancies of a year (only those that name the value)."""
    cond = "year = %s AND (%s::text IS NULL OR %s = ANY(skills))"
    params = (year, skill, skill)
    levels = {r["level"]: r["n"] for r in conn.execute(
        f"SELECT level, count(*) AS n FROM vacancies WHERE {cond} AND level IS NOT NULL GROUP BY level", params)}
    fmt = {r["work_format"]: r["n"] for r in conn.execute(
        f"SELECT work_format, count(*) AS n FROM vacancies WHERE {cond} AND work_format IS NOT NULL GROUP BY work_format", params)}
    total = sum(levels.values())
    named = sum(fmt.values())
    return (
        {k: round(v / total, 3) for k, v in levels.items()} if total else {},
        round(fmt.get("remote", 0) / named, 3) if named else None,
    )
