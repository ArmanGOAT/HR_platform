"""Ingest worker: takes a job from the Redis queue and turns the original file into anonymized chunks
(docs/ARCHITECTURE.md, 6.3). The text work itself is done by the hr_core library.

Logs never contain resume text, names, contacts or file names: only the first 12 characters of the id,
statuses and counts. For exceptions only the type is logged, because messages can contain data.
"""
import json
import logging
import os
import signal
import sys
import time

import redis
from hr_core.pipeline import process_resume
from hr_core.skills import load_skills

import store

QUEUE = "ingest"
DEAD_QUEUE = "ingest:dlq"      # jobs that failed three times
MAX_ATTEMPTS = 3
RETRY_DELAY = 2                # seconds to wait before a job goes back to the queue
BLOCK_SECONDS = 5              # how long one BLPOP waits for a job
SOCKET_TIMEOUT = BLOCK_SECONDS + 10  # must be longer than BLPOP, or the client times out first
log = logging.getLogger("ingest")
running = True


def _stop(*_):
    global running
    running = False


def next_step(attempt: int) -> str:
    """After an unexpected error: 'retry' while attempts are left, else 'dead' (dead letter queue)."""
    return "retry" if attempt < MAX_ATTEMPTS else "dead"


def process_job(job: dict, queue, s3, secret: str, skills) -> None:
    resume_id = job["resume_id"]
    short = resume_id[:12]
    with store.connect() as conn:
        if not store.set_status(conn, resume_id, "processing"):
            log.warning("resume %s not found, job skipped", short)
            return
    started = time.monotonic()
    data, kind = store.download_original(s3, resume_id)
    result = process_resume(data, kind, secret, skills) if kind else None

    with store.connect() as conn:  # one transaction: row + chunks
        if result is None or result.status == "failed":
            error = result.error if result else "broken_file"  # unknown file type
            store.set_status(conn, resume_id, "failed", error)  # a property of the file: no retry
            log.info("resume %s failed: %s (%.1f s)", short, error, time.monotonic() - started)
            return
        store.save_ready(conn, resume_id, result)
    queue.publish("resume.ready", json.dumps({"resume_id": resume_id}))
    log.info("resume %s ready: %d chunks, %d skills, ocr=%s, %.1f s",
             short, len(result.chunks), len(result.skills), result.ocr_used, time.monotonic() - started)


def handle_error(job: dict, queue, exc: Exception) -> None:
    attempt = job.get("attempt", 1)
    short = job["resume_id"][:12]
    log.error("resume %s attempt %d crashed: %s", short, attempt, type(exc).__name__)
    if next_step(attempt) == "retry":
        time.sleep(RETRY_DELAY)
        queue.rpush(QUEUE, json.dumps({**job, "attempt": attempt + 1}))
        return
    try:
        with store.connect() as conn:
            store.set_status(conn, job["resume_id"], "failed", "processing_error")
    except Exception as db_exc:
        log.error("resume %s could not be marked failed: %s", short, type(db_exc).__name__)
    queue.rpush(DEAD_QUEUE, json.dumps(job))
    log.error("resume %s moved to %s", short, DEAD_QUEUE)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    secret = os.environ.get("PERSON_KEY_SECRET", "")
    if not secret:
        log.error("PERSON_KEY_SECRET is not set: add it to .env (see .env.example)")
        sys.exit(1)
    skills = load_skills(os.environ.get("SKILLS_PATH", "/app/configs/skills.json"))
    signal.signal(signal.SIGTERM, _stop)
    queue = redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=SOCKET_TIMEOUT)
    s3 = store.s3_client()
    log.info("waiting for jobs on '%s'", QUEUE)
    while running:
        try:
            item = queue.blpop([QUEUE], timeout=BLOCK_SECONDS)
        except (redis.ConnectionError, redis.TimeoutError) as exc:
            log.warning("redis unavailable (%s), retrying in 2 s", type(exc).__name__)
            time.sleep(2)
            continue
        if item is None:
            continue
        job = json.loads(item[1])
        try:
            process_job(job, queue, s3, secret, skills)
        except Exception as exc:  # DB, MinIO or a bug: retry, never crash the loop
            handle_error(job, queue, exc)
    log.info("stopped")


if __name__ == "__main__":
    main()
