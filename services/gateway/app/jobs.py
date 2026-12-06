"""Redis job queue: the gateway puts "process this resume" jobs, the ingest worker takes them.

Named jobs.py rather than queue.py so it is never confused with Python's standard `queue` module.
"""
import json

import redis

from app.config import settings

_client = None


def client() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(settings.redis_url, socket_timeout=5)
    return _client


def enqueue_ingest(resume_id: str) -> None:
    """RPUSH adds to the end of the list; the worker takes from the front with BLPOP, so jobs run in order."""
    client().rpush(settings.ingest_queue, json.dumps({"resume_id": resume_id}))


def check() -> None:
    client().ping()
