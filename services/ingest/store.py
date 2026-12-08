"""Postgres and MinIO helpers for the ingest worker (tables: infra/postgres/init.sql)."""
import os

import boto3
import psycopg
from botocore.config import Config

RAW_BUCKET = "raw-pii"  # originals with personal data

# ContentType of the stored original -> the kind hr_core understands
KIND_BY_CONTENT_TYPE = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "image/png": "png",
    "image/jpeg": "jpg",
}


def connect() -> psycopg.Connection:
    """One connection per job; `with connect() as conn` commits on success and rolls back on error."""
    return psycopg.connect(os.environ["POSTGRES_DSN"], connect_timeout=5)


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT"],
        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
        region_name="us-east-1",  # MinIO ignores the region, but boto3 needs one
        config=Config(connect_timeout=3, read_timeout=30, retries={"max_attempts": 2}),
    )


def download_original(s3, resume_id: str) -> tuple[bytes, str | None]:
    """Returns (file bytes, kind). The kind is None if the ContentType is unknown."""
    obj = s3.get_object(Bucket=RAW_BUCKET, Key=resume_id)
    return obj["Body"].read(), KIND_BY_CONTENT_TYPE.get(obj["ContentType"])


def set_status(conn: psycopg.Connection, resume_id: str, status: str, error: str | None = None) -> bool:
    """Sets the status; processed_at is set when the processing is over. False if the resume does not exist."""
    done = status in ("ready", "failed")
    cur = conn.execute(
        "UPDATE resumes SET status = %s, error = %s, "
        "processed_at = CASE WHEN %s THEN now() ELSE processed_at END WHERE id = %s",
        (status, error, done, resume_id),
    )
    return cur.rowcount == 1


def save_ready(conn: psycopg.Connection, resume_id: str, result) -> None:
    """Writes the result and replaces the chunks. The caller commits both in one transaction."""
    conn.execute(
        "UPDATE resumes SET status = 'ready', error = NULL, language = %s, supported = %s, ocr_used = %s, "
        "pages = %s, skills = %s, person_key = %s, processed_at = now() WHERE id = %s",
        (result.language, result.supported, result.ocr_used, result.pages,
         result.skills, result.person_key, resume_id),
    )
    conn.execute("DELETE FROM chunks WHERE resume_id = %s", (resume_id,))
    for n, chunk in enumerate(result.chunks):
        conn.execute(
            "INSERT INTO chunks (id, resume_id, position, section, text) VALUES (%s, %s, %s, %s, %s)",
            (f"{resume_id}:{n}", resume_id, n, chunk.section, chunk.text),
        )
