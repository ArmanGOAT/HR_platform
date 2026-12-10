"""Learning-to-rank: a linear model over a few signals, trained pairwise on human labels (offline/eval/train_ltr.py).

Features are computed here, in one place, so training and serving use the same code.
"""
import json
import math
import os
from pathlib import Path

import numpy as np

from . import Ranker
from .bm25 import Bm25Ranker
from .encoder import EncoderRanker, min_max
from .keyword import KeywordRanker

FEATURES = ["matched", "coverage", "missing", "bm25", "encoder", "log_chunks"]
DEPTH = 100  # candidates = union of the top-100 of keyword, bm25 and encoder


def candidate_features(query, index, depth=DEPTH):
    """(resume ids, matrix with one row per resume and one column per name in FEATURES)."""
    keyword = KeywordRanker().score(query, index)
    bm25 = Bm25Ranker().score(query, index)
    encoder = EncoderRanker().score(query, index) if index.vectors is not None else {}
    top = lambda s: sorted(s, key=lambda r: (-s[r], r))[:depth]
    ids = sorted(set(top(keyword)) | set(top(bm25)) | set(top(encoder)))
    # bm25 and encoder are min-max normalised inside this vacancy's candidate set
    bm25_n = min_max({r: bm25.get(r, 0.0) for r in ids})
    encoder_n = min_max({r: encoder.get(r, 0.0) for r in ids})
    wanted = max(len({s.lower() for s in query.skills}), 1)
    rows = []
    for r in ids:
        hits = keyword.get(r, 0.0)
        rows.append([hits, hits / wanted, wanted - hits, bm25_n[r], encoder_n[r],
                     math.log(1 + len(index.resumes[r].chunks))])
    return ids, np.array(rows).reshape(len(ids), len(FEATURES))


class LtrRanker(Ranker):
    id = "ltr"
    name = "Learning to rank (pairwise)"
    version = "v1"
    description = "Linear model over skill match, BM25 and encoder signals, trained on label order inside each vacancy."

    def __init__(self):
        path = Path(os.environ.get("MODELS_DIR", "/app/models")) / "ltr" / "weights.json"
        self.model = json.loads(path.read_text()) if path.exists() else None  # None: ranker is not listed

    def available(self, index):
        return self.model is not None

    def score(self, query, index):
        ids, x = candidate_features(query, index)
        m = self.model
        x = x[:, [FEATURES.index(f) for f in m["features"]]]  # only the features the weights file names
        z = (x - np.array(m["mean"])) / np.array(m["std"])
        return dict(zip(ids, (z @ np.array(m["weights"])).tolist()))
