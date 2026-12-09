from . import Ranker


class Bm25Ranker(Ranker):
    id = "bm25"
    name = "BM25 over chunks"
    version = "0.1.0"
    description = "Own BM25 (k1=1.5, b=0.75) on resume chunks; a resume scores as its best chunk."

    def score(self, query, index):
        # max over chunks, not sum: a long resume must not win only because it has more chunks
        scores: dict[str, float] = {}
        for i, s in index.bm25.scores(query.tokens).items():
            rid = index.chunks[i].resume_id
            scores[rid] = max(scores.get(rid, 0.0), s)
        return scores
