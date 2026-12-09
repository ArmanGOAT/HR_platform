from . import Ranker
from .bm25 import Bm25Ranker


class EncoderRanker(Ranker):
    id = "encoder"
    name = "Own encoder (semantic)"
    version = "v1"
    description = "Cosine between the query and resume chunks from our numpy encoder; a resume scores as its best chunk."

    def available(self, index):
        return index.vectors is not None

    def score(self, query, index):
        query_vector = index.encoder.encode([query.text])[0]
        similarities = index.vectors @ query_vector  # vectors are L2-normalised, so this is cosine
        scores: dict[str, float] = {}
        for chunk, sim in zip(index.chunks, similarities):
            if chunk.resume_id not in scores or sim > scores[chunk.resume_id]:
                scores[chunk.resume_id] = float(sim)
        return scores


def min_max(scores: dict[str, float]) -> dict[str, float]:
    """Scale to [0, 1]; all-equal scores become 0."""
    if not scores:
        return {}
    low, high = min(scores.values()), max(scores.values())
    span = high - low or 1.0
    return {rid: (s - low) / span for rid, s in scores.items()}


def mix(bm25: dict[str, float], encoder: dict[str, float], alpha: float) -> dict[str, float]:
    """alpha * normalised BM25 + (1 - alpha) * normalised cosine. A resume BM25 did not match gets 0 from BM25."""
    candidates = set(bm25) | set(encoder)
    b = min_max({rid: bm25.get(rid, 0.0) for rid in candidates})
    e = min_max({rid: encoder.get(rid, 0.0) for rid in candidates})
    return {rid: alpha * b[rid] + (1 - alpha) * e[rid] for rid in candidates}


class HybridRanker(Ranker):
    id = "hybrid"
    name = "Hybrid (BM25 + encoder)"
    version = "v1"
    description = "alpha * BM25 + (1 - alpha) * encoder cosine, each min-max normalised; alpha is hybrid_alpha in serving.json."
    alpha = 0.5  # main.py overwrites it from serving.json

    def available(self, index):
        return index.vectors is not None

    def score(self, query, index):
        return mix(Bm25Ranker().score(query, index), EncoderRanker().score(query, index), self.alpha)
