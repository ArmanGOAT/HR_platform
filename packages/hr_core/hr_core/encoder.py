"""Numpy-only text encoder: serving needs no torch.

text -> lowercase words (c++, c#, .net kept) -> ids of the words in the vocab;
        a word missing from the vocab is replaced by its hashed character trigrams (typos, rare words)
     -> mean of the embedding rows -> one linear layer -> L2 normalisation.
The same tokenizer is used by training, so train and serve cannot drift apart.
"""
import json
import re
import zlib
from pathlib import Path

import numpy as np

TAGS = re.compile(r"\[[A-Z_]+\]")  # anonymization tags like [EMAIL]
WORD = re.compile(r"[a-zа-яё0-9][a-zа-яё0-9+#.]*|[+#]+", re.I)
MAX_WORDS = 256  # long texts are cut: the start of a chunk/post is the most informative


def words(text):
    found = WORD.findall(TAGS.sub(" ", text).lower())
    return [w.strip(".") or w for w in found][:MAX_WORDS]


def trigram_ids(word, buckets):
    padded = f"<{word}>"
    # crc32 is stable between runs/machines (Python's hash() is not)
    return [zlib.crc32(padded[i:i + 3].encode()) % buckets for i in range(len(padded) - 2)]


def token_ids(text, vocab, buckets):
    """Ids into one table: [0, len(vocab)) words, then `buckets` trigram slots."""
    ids = []
    for w in words(text):
        if w in vocab:
            ids.append(vocab[w])
        else:  # unknown word: fall back to its character trigrams
            ids += [len(vocab) + t for t in trigram_ids(w, buckets)]
    return ids or [len(vocab)]  # empty text still gets one (trigram) id


class Encoder:
    def __init__(self, emb, proj, vocab, buckets):
        self.emb, self.proj, self.vocab, self.buckets = emb, proj, vocab, buckets

    def encode(self, texts):
        out = np.zeros((len(texts), self.emb.shape[1]), dtype=np.float32)
        for i, text in enumerate(texts):
            out[i] = self.emb[token_ids(text, self.vocab, self.buckets)].mean(axis=0)
        out = out @ self.proj
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def load(path):
    path = Path(path)
    config = json.load(open(path / "config.json"))
    vocab = json.load(open(path / "vocab.json"))
    weights = np.load(path / "weights.npz")
    return Encoder(weights["emb"], weights["proj"], vocab, config["buckets"])


_default = None


def encode(texts, path=None):
    """Module-level convenience: encode(texts) after load, or with an explicit path."""
    global _default
    if path is not None:
        _default = load(path)
    return _default.encode(texts)
