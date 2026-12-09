"""Puts resumes that failed with error 'needs_ocr' back into the ingest queue (run after OCR was enabled).

Runs inside the ingest container (see README.md). Prints only the number of resumes.
"""
import json
import os

import psycopg
import redis


def main() -> None:
    queue = redis.Redis.from_url(os.environ["REDIS_URL"])
    with psycopg.connect(os.environ["POSTGRES_DSN"]) as conn:
        rows = conn.execute(
            "UPDATE resumes SET status = 'queued', error = NULL, processed_at = NULL "
            "WHERE error = 'needs_ocr' RETURNING id"
        ).fetchall()
    # the transaction is committed here: the worker must find the new status
    for (resume_id,) in rows:
        queue.rpush("ingest", json.dumps({"resume_id": resume_id}))
    print(f"requeued {len(rows)} resumes")


if __name__ == "__main__":
    main()
