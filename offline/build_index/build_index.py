"""Encode every chunk of the ready English resumes and save the vector index.

  python offline/build_index/build_index.py --version v1 [--api http://127.0.0.1:8000]

index.npz: vectors (n, dim) float32, resume_id (n,), position (n,) = chunk number inside its resume.
A resume's score for a query = max cosine over its chunks (see search() below).
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "offline/train"))
import pairs  # noqa: E402  (reuses load_resumes; also puts hr_core on the path)
import encoder_numpy  # noqa: E402


def search(encoder, index, query, top=10):
    """Return [(resume_id, score)] best first; vectors are normalised, so dot product = cosine."""
    sims = index["vectors"] @ encoder.encode([query])[0]
    best = {}
    for sim, rid in zip(sims, index["resume_id"]):
        best[rid] = max(best.get(rid, -1.0), float(sim))
    return sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))[:top]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--cache", default=None, help="optional json cache of resumes (skips the gateway)")
    args = ap.parse_args()
    folder = ROOT / "models/encoder" / args.version
    encoder = encoder_numpy.load(folder)

    start = time.time()
    resumes = pairs.load_resumes(args.api, Path(args.cache) if args.cache else None)
    ids, positions, texts = [], [], []
    for r in resumes:
        for pos, chunk in enumerate(r["chunks"]):
            ids.append(r["id"])
            positions.append(pos)
            texts.append(chunk["text"])
    vectors = encoder.encode(texts).astype(np.float32)
    np.savez(folder / "index.npz", vectors=vectors, resume_id=np.array(ids), position=np.array(positions))
    print(f"resumes {len(resumes)}  chunks {len(texts)}  dim {vectors.shape[1]}  "
          f"time {time.time() - start:.1f}s  -> {folder / 'index.npz'}")


if __name__ == "__main__":
    main()
