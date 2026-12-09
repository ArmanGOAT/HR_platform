"""Our own BM25 (Okapi, Lucene-style idf) over a list of tokenized documents."""
import math
from collections import Counter

K1 = 1.5
B = 0.75


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = K1, b: float = B):
        self.k1, self.b = k1, b
        self.n = len(docs)
        self.lengths = [len(d) for d in docs]
        self.avg_len = sum(self.lengths) / self.n if self.n else 0.0
        # term -> [(doc number, term frequency in that doc)]
        self.postings: dict[str, list[tuple[int, int]]] = {}
        for i, doc in enumerate(docs):
            for term, tf in Counter(doc).items():
                self.postings.setdefault(term, []).append((i, tf))

    def df(self, term: str) -> int:
        return len(self.postings.get(term, ()))

    def idf(self, term: str) -> float:
        df = self.df(term)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def scores(self, query_terms: list[str]) -> dict[int, float]:
        """Score of every document that contains at least one query term. Each distinct term counts once."""
        result: dict[int, float] = {}
        for term in set(query_terms):
            idf = self.idf(term)
            for i, tf in self.postings.get(term, ()):
                norm = 1 - self.b + self.b * self.lengths[i] / self.avg_len
                result[i] = result.get(i, 0.0) + idf * tf * (self.k1 + 1) / (tf + self.k1 * norm)
        return result
