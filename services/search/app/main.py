"""Search service (docs/ARCHITECTURE.md, 6.4). The gateway proxies /api/search and /api/rankers here.

The active ranker comes from configs/serving.json; a request may name another one.
"""
import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from hr_core.skills import load_skills
from pydantic import BaseModel, Field

from .index import IndexHolder
from .rankers import RANKERS
from .rankers.ltr import FEATURES, candidate_features
from .search import run_search, understand

VERSION = "0.2.0"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
log = logging.getLogger("search")

CONFIG_PATH = Path(os.environ.get("SERVING_CONFIG", "/app/configs/serving.json"))
SERVING = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
SKILLS = load_skills(os.environ.get("SKILLS_PATH", CONFIG_PATH.parent / "skills.json"))
holder: IndexHolder | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global holder
    RANKERS["hybrid"].alpha = SERVING.get("hybrid_alpha", 0.5)
    # the version shown in /rankers is the encoder actually loaded from serving.json
    RANKERS["encoder"].version = RANKERS["hybrid"].version = SERVING.get("encoder_version") or ""
    holder = IndexHolder(SERVING.get("encoder_version"))
    holder.start()
    yield


app = FastAPI(title="HR Platform Search", version=VERSION, lifespan=lifespan)


class Filters(BaseModel):
    min_experience_years: float | None = Field(None, ge=0)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=20_000)
    top_k: int = Field(50, ge=1, le=200)
    ranker: str | None = None
    filters: Filters | None = None


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": VERSION, "ranker": SERVING["ranker"],
            "index_version": SERVING.get("index_version"),
            "resumes": len(holder.index.resumes) if holder else 0}


@app.get("/rankers")
def rankers() -> dict:
    items = [{"id": r.id, "name": r.name, "version": r.version, "description": r.description}
             for r in RANKERS.values() if r.available(holder.index)]
    return {"default": SERVING["ranker"], "items": items}


@app.post("/features")
def features(req: SearchRequest):
    """Internal (the gateway does not proxy it): candidates of a query and their feature numbers, for training."""
    ids, x = candidate_features(understand(req.query, SKILLS), holder.index)
    return {"names": FEATURES, "ids": ids, "x": x.round(6).tolist()}


@app.post("/search")
def search(req: SearchRequest):
    started = time.perf_counter()
    ranker = RANKERS.get(req.ranker or SERVING["ranker"])
    if ranker is None or not ranker.available(holder.index):
        return error(400, "unknown_ranker", "Unknown ranker. See GET /api/rankers.")
    if not req.query.strip():
        return error(400, "empty_query", "The query is empty.")
    query = understand(req.query, SKILLS)
    filters = req.filters.model_dump() if req.filters else None
    found = run_search(query, ranker, holder.index, req.top_k, filters)
    took_ms = round((time.perf_counter() - started) * 1000)
    log.info("search ranker=%s took_ms=%d results=%d", ranker.id, took_ms, len(found["results"]))
    return {
        "search_id": "s_" + uuid.uuid4().hex[:12],
        "ranker": {"id": ranker.id, "version": ranker.version},
        "took_ms": took_ms,
        "total_candidates": found["total_candidates"],
        "query_terms": [s.lower() for s in query.skills],
        "results": found["results"],
    }
