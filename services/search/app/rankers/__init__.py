"""Rankers behind one interface: score(query, index) -> {resume_id: score}. Higher is better.

To add a ranker: write a class with id/name/version/description and a score() method,
then put one instance into RANKERS below. serving.json ("ranker") picks the default.
"""
from dataclasses import dataclass

from ..index import Index


@dataclass
class Query:
    text: str
    tokens: list[str]  # tokenized text (stopwords removed)
    skills: list[str]  # canonical skills found in the text


class Ranker:
    id = ""
    name = ""
    version = ""
    description = ""

    def available(self, index: Index) -> bool:
        return True

    def score(self, query: Query, index: Index) -> dict[str, float]:
        raise NotImplementedError


from .bm25 import Bm25Ranker  # noqa: E402
from .encoder import EncoderRanker, HybridRanker  # noqa: E402
from .keyword import KeywordRanker  # noqa: E402
from .ltr import LtrRanker  # noqa: E402

# encoder and hybrid report available() = False when the encoder files were not found
RANKERS: dict[str, Ranker] = {r.id: r for r in (KeywordRanker(), Bm25Ranker(), EncoderRanker(), HybridRanker(), LtrRanker())}
