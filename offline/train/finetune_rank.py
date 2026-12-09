"""Fine-tune the encoder on human relevance labels with a pairwise ranking loss (RankNet).

Uses ONLY vacancies with split "dev" (the "test" vacancies stay untouched for the final evaluation).
qrels is TREC format: "vacancy_id 0 resume_id label", label 0/1/2.

  python offline/train/finetune_rank.py --qrels path/to/qrels.txt --base v2 --out v2-rank
"""
import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

import pairs as P
from encoder_numpy import token_ids
from train_encoder import BUCKETS, TEMP, Tower, to_numpy_encoder

ROOT = P.ROOT


def load_base(folder):
    vocab = json.load(open(folder / "vocab.json"))
    weights = np.load(folder / "weights.npz")
    model = Tower(len(vocab) + BUCKETS)
    model.emb.weight.data = torch.tensor(weights["emb"])
    model.proj.weight.data = torch.tensor(weights["proj"].T.copy())  # inverse of to_numpy_encoder
    return model, vocab


def read_qrels(path, dev_ids):
    labels = defaultdict(dict)
    for line in open(path):
        vid, _, rid, label = line.split()
        if vid in dev_ids:
            labels[vid][rid] = int(label)
    return labels


def resume_scores(model, vocab, query_ids, resume_chunks):
    """Score of a resume = max cosine over its chunks (same rule as the search index)."""
    q = model([query_ids])[0]
    chunk_lists = [c for chunks in resume_chunks for c in chunks]
    vectors = model(chunk_lists)
    sims = vectors @ q
    scores, k = [], 0
    for chunks in resume_chunks:
        scores.append(sims[k:k + len(chunks)].max())
        k += len(chunks)
    return torch.stack(scores)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qrels", required=True)
    ap.add_argument("--base", default="v2")
    ap.add_argument("--out", default="v2-rank")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--lr", type=float, default=1e-4)  # small: only ~dozens of labelled vacancies
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--cache", default=None, help="optional json cache of resumes outside the repo")
    args = ap.parse_args()
    random.seed(0)
    torch.manual_seed(0)

    base = ROOT / "models/encoder" / args.base
    model, vocab = load_base(base)
    vacancies = {v["id"]: v["text"] for v in json.load(open(ROOT / "data/labeling/vacancies.json"))
                 if v["split"] == "dev"}
    labels = read_qrels(args.qrels, set(vacancies))
    resumes = {r["id"]: [token_ids(c["text"], vocab, BUCKETS) for c in r["chunks"]]
               for r in P.load_resumes(args.api, Path(args.cache) if args.cache else None)}
    print("dev vacancies with labels:", len(labels), " judgments:", sum(len(v) for v in labels.values()))

    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    for epoch in range(1, args.epochs + 1):
        losses = []
        order = sorted(labels)
        random.shuffle(order)
        for vid in order:
            rids = [r for r in labels[vid] if r in resumes]
            lab = torch.tensor([labels[vid][r] for r in rids])
            better = lab[:, None] > lab[None, :]  # [i, j] = resume i is more relevant than j
            if not better.any():
                continue  # all labels equal: nothing to rank
            s = resume_scores(model, vocab, token_ids(vacancies[vid], vocab, BUCKETS), [resumes[r] for r in rids])
            diff = (s[:, None] - s[None, :]) / TEMP  # cosines are close to each other: scale them up
            loss = F.softplus(-diff[better]).mean()  # RankNet
            opt.zero_grad()
            loss.backward()
            opt.step()
            losses.append(loss.item())
        print(f"epoch {epoch}  ranking loss {np.mean(losses):.4f}")

    out = ROOT / "models/encoder" / args.out
    out.mkdir(parents=True, exist_ok=True)
    enc = to_numpy_encoder(model, vocab)
    np.savez(out / "weights.npz", emb=enc.emb, proj=enc.proj)
    shutil.copy(base / "vocab.json", out / "vocab.json")
    config = json.load(open(base / "config.json"))
    config.update({"finetuned_from": args.base, "rank_epochs": args.epochs, "rank_lr": args.lr})
    json.dump(config, open(out / "config.json", "w"), indent=1)
    print("saved to", out, "(run build_index.py --version", args.out, "to index it)")


if __name__ == "__main__":
    main()
