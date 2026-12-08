"""Bulk import of the Telegram resumes (PDFs) into the platform.

Runs inside the ingest container (see README.md). For each PDF: file -> MinIO, row -> Postgres, job -> Redis,
the same order as in the gateway. Safe to re-run: files already in the database are counted as duplicates.
The original file name is never stored or printed: it often contains a person's name.
"""
import argparse
import hashlib
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import boto3
import psycopg
import redis

RAW_BUCKET = "raw-pii"
NAME_END = re.compile(r"_(\d{4}-\d{2}-\d{2})_(\d+)\.pdf$")  # "<anything>_YYYY-MM-DD_<post id>.pdf"


def parse_post(filename: str) -> tuple[datetime, int] | None:
    """Returns (post date at midnight UTC, post id) from the file name, or None if the name does not fit."""
    match = NAME_END.search(filename)
    if match is None:
        return None
    try:
        day = datetime.strptime(match.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:  # e.g. 2022-13-45
        return None
    return day, int(match.group(2))


def import_file(path: Path, counts: Counter, conn, s3, queue) -> None:
    post = parse_post(path.name)
    if post is None:
        counts["skipped: no date in name"] += 1
        return
    try:
        data = path.read_bytes()
    except OSError:
        counts["skipped: read error"] += 1
        return
    if not data.startswith(b"%PDF-"):  # iCloud placeholder or truncated file
        counts["skipped: not a PDF"] += 1
        return
    resume_id = hashlib.sha256(data).hexdigest()
    if conn.execute("SELECT 1 FROM resumes WHERE id = %s", (resume_id,)).fetchone():
        counts["duplicates"] += 1
        return
    s3.put_object(Bucket=RAW_BUCKET, Key=resume_id, Body=data, ContentType="application/pdf")
    conn.execute(
        "INSERT INTO resumes (id, source, consent, uploaded_at) VALUES (%s, 'telegram', false, %s) "
        "ON CONFLICT (id) DO NOTHING",
        (resume_id, post[0]),
    )
    conn.commit()  # commit before the job: the worker must find the row
    queue.rpush("ingest", json.dumps({"resume_id": resume_id}))
    counts["imported"] += 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Telegram resume PDFs.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--limit", type=int, default=None, help="stop after N imported files")
    args = parser.parse_args()

    conn = psycopg.connect(os.environ["POSTGRES_DSN"])
    s3 = boto3.client(
        "s3", endpoint_url=os.environ["S3_ENDPOINT"], region_name="us-east-1",
        aws_access_key_id=os.environ["S3_ACCESS_KEY"], aws_secret_access_key=os.environ["S3_SECRET_KEY"],
    )
    queue = redis.Redis.from_url(os.environ["REDIS_URL"])

    counts: Counter = Counter()
    files = sorted(args.folder.glob("*.pdf"))
    for i, path in enumerate(files, start=1):
        import_file(path, counts, conn, s3, queue)
        if i % 100 == 0:
            print(f"{i}/{len(files)} files checked, {counts['imported']} imported")
        if args.limit is not None and counts["imported"] >= args.limit:
            break
    print(f"imported: {counts['imported']}, duplicates: {counts['duplicates']}")
    for reason, n in sorted(counts.items()):
        if reason.startswith("skipped"):
            print(f"{reason}: {n}")


if __name__ == "__main__":
    main()
