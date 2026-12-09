"""In-memory index of ready resumes, loaded from Postgres and refreshed when the set of ready resumes changes."""
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from hr_core.tokenize import tokenize

from .bm25 import BM25

log = logging.getLogger("search.index")
READY = "status = 'ready' AND supported = true"


@dataclass
class Chunk:
    id: str
    resume_id: str
    section: str
    text: str  # anonymized
    tokens: list[str] = field(default_factory=list)


@dataclass
class Resume:
    id: str
    person_key: str | None
    title: str | None
    skills: list[str]
    experience_years: float | None
    chunks: list[Chunk] = field(default_factory=list)


class Index:
    """resumes by id + all chunks in one list + BM25 over the chunks."""

    def __init__(self, resumes: list[Resume], encoder=None):
        self.resumes = {r.id: r for r in resumes}
        self.chunks = [c for r in resumes for c in r.chunks]
        for c in self.chunks:
            c.tokens = tokenize(c.text)
        self.bm25 = BM25([c.tokens for c in self.chunks])
        # encoder rankers need these; None means "encoder files not found"
        self.encoder = encoder
        self.vectors = encoder.encode([c.text for c in self.chunks]) if encoder else None  # one row per chunk


def _connect():
    import psycopg  # imported here so the unit tests run without a database driver

    return psycopg.connect(os.environ["POSTGRES_DSN"], connect_timeout=5)


def ready_signature() -> tuple:
    """(count, last processed_at) of ready resumes: changes on upload and on delete."""
    with _connect() as conn:
        return conn.execute(f"SELECT count(*), max(processed_at) FROM resumes WHERE {READY}").fetchone()


def load_index(encoder=None) -> Index:
    with _connect() as conn:
        rows = conn.execute(
            f"SELECT id, person_key, title, skills, experience_years FROM resumes WHERE {READY}"
        ).fetchall()
        resumes = [Resume(r[0].strip(), r[1], r[2], list(r[3] or []), r[4]) for r in rows]
        by_id = {r.id: r for r in resumes}
        chunk_rows = conn.execute(
            "SELECT c.id, c.resume_id, c.section, c.text FROM chunks c "
            "JOIN resumes r ON r.id = c.resume_id WHERE r.status = 'ready' AND r.supported = true "
            "ORDER BY c.resume_id, c.position"
        ).fetchall()
    for cid, rid, section, text in chunk_rows:
        by_id[rid.strip()].chunks.append(Chunk(cid, rid.strip(), section, text))
    return Index(resumes, encoder)


def load_encoder(version: str | None):
    """The encoder from models/encoder/<encoder_version>, or None if the files are missing."""
    path = Path(os.environ.get("MODELS_DIR", "/app/models")) / "encoder" / str(version)
    if not version or not (path / "weights.npz").exists():
        log.warning("encoder not found, only keyword and bm25 rankers are available")
        return None
    from hr_core.encoder import load  # numpy is only needed when the encoder exists
    return load(path)


class IndexHolder:
    """Keeps the current index; a background thread reloads it when the set of ready resumes changes."""

    def __init__(self, encoder_version: str | None = None, interval: float = 30.0):
        self.encoder = load_encoder(encoder_version)
        self.index = load_index(self.encoder)
        self.signature = ready_signature()
        self.interval = interval
        log.info("index loaded: %d resumes, %d chunks", len(self.index.resumes), len(self.index.chunks))

    def start(self) -> None:
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        while True:
            time.sleep(self.interval)
            try:
                signature = ready_signature()
                if signature != self.signature:
                    self.index = load_index(self.encoder)  # swap the whole object: readers never see a half-built index
                    self.signature = signature
                    log.info("index reloaded: %d resumes", len(self.index.resumes))
            except Exception:
                log.exception("index refresh failed")
