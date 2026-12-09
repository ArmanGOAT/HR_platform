"""Postgres access from the host: Postgres has no host port, so everything goes through
`docker compose exec postgres psql` (same idea as offline/bootstrap)."""
from __future__ import annotations

import csv
import io
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PSQL = ["docker", "compose", "exec", "-T", "postgres", "sh", "-c",
        'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -q']


def psql(sql: str) -> str:
    done = subprocess.run(PSQL, input=sql, capture_output=True, text=True, cwd=ROOT)
    if done.returncode:
        raise RuntimeError("psql failed: " + done.stderr.strip()[:500])
    return done.stdout


def read_resumes() -> list[dict]:
    """Ready resumes: date and skills only, one per person (the earliest one). No ids, no text."""
    sql = """COPY (
        SELECT DISTINCT ON (COALESCE(person_key, id)) uploaded_at::date, array_to_string(skills, '|')
        FROM resumes WHERE status = 'ready'
        ORDER BY COALESCE(person_key, id), uploaded_at
    ) TO STDOUT WITH CSV"""
    out = psql(sql)
    return [{"date": str(d), "skills": s.split("|") if s else []} for d, s in csv.reader(io.StringIO(out))]


def _cell(value) -> str:
    """One value in COPY text format: \\N is NULL, tab / newline / backslash are escaped."""
    if value is None:
        return "\\N"
    if isinstance(value, (list, tuple)):  # Postgres array literal
        inner = ",".join('"' + str(x).replace("\\", "\\\\").replace('"', '\\"') + '"' for x in value)
        value = "{" + inner + "}"
    return str(value).replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def copy_block(table: str, columns: list[str], rows: list[list]) -> str:
    lines = "\n".join("\t".join(_cell(v) for v in row) for row in rows)
    return f"COPY {table} ({', '.join(columns)}) FROM STDIN;\n{lines}\n\\.\n"


def reload(tables: dict[str, tuple[list[str], list[list]]]) -> None:
    """Create the tables if needed, then replace the content of each given table in one transaction."""
    sql = (ROOT / "offline" / "market" / "market_tables.sql").read_text()
    sql += "BEGIN;\nTRUNCATE " + ", ".join(tables) + ";\n"
    for name, (columns, rows) in tables.items():
        sql += copy_block(name, columns, rows)
    sql += "COMMIT;\n"
    psql(sql)
