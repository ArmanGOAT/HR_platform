"""Train the contrastive text encoder from scratch (PyTorch, CPU).

Pairs (a, b) that belong together are pulled close, all other texts in the batch are pushed
away (InfoNCE with in-batch negatives, symmetric). One shared tower encodes both sides.

  python offline/train/train_encoder.py --version v1 [--cross] [--minutes 20]
"""
import argparse
import json
import random
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.feature_extraction.text import TfidfVectorizer

import pairs as P
from encoder_numpy import Encoder, token_ids, words

ROOT = P.ROOT
DIM, BUCKETS, TEMP, BATCH = 128, 20000, 0.05, 256
SCRATCH = Path("/private/tmp/claude-501/s/151356534459/scratchpad")  # resume cache, not in the repo


def build_vocab(train_pairs, min_count=3, max_size=30000):
    counts = Counter(w for _, a, b in train_pairs for w in set(words(a) + words(b)))
    common = [w for w, c in counts.most_common(max_size) if c >= min_count]
    return {w: i for i, w in enumerate(common)}


def tokenize(pairs, vocab):
    return [(token_ids(a, vocab, BUCKETS), token_ids(b, vocab, BUCKETS)) for _, a, b in pairs]


# ---------- model: embedding bag (mean pooling) + one linear layer + L2 norm ----------

class Tower(nn.Module):
    def __init__(self, n_ids):
        super().__init__()
        self.emb = nn.EmbeddingBag(n_ids, DIM, mode="mean")
        self.proj = nn.Linear(DIM, DIM, bias=False)
        nn.init.normal_(self.emb.weight, std=0.1)

    def forward(self, id_lists):
        flat = torch.tensor([i for ids in id_lists for i in ids])
        offsets = torch.tensor([0] + [len(ids) for ids in id_lists[:-1]]).cumsum(0)
        return F.normalize(self.proj(self.emb(flat, offsets)), dim=1)


def step_loss(model, batch):
    a = model([x for x, _ in batch])
    b = model([y for _, y in batch])
    logits = a @ b.T / TEMP
    target = torch.arange(len(batch))  # the i-th a belongs to the i-th b, all others are negatives
    return (F.cross_entropy(logits, target) + F.cross_entropy(logits.T, target)) / 2


def to_numpy_encoder(model, vocab):
    """Same weights in the format of encoder_numpy: proj is stored so that out = mean @ proj."""
    emb = model.emb.weight.detach().numpy().copy()
    proj = model.proj.weight.detach().numpy().T.copy()
    return Encoder(emb, proj, vocab, BUCKETS)


# ---------- validation: for each a, rank all b of the validation set ----------

def retrieval_scores(sim, docs):
    # a candidate from the same document (another chunk of the same resume) is not a mistake
    docs = np.array(docs)
    other = docs[:, None] != docs[None, :]
    ranks = ((sim > np.diag(sim)[:, None]) & other).sum(axis=1) + 1
    return {"recall@1": float((ranks == 1).mean()), "recall@10": float((ranks <= 10).mean()),
            "mrr": float((1.0 / ranks).mean())}


def evaluate(encoder, val_pairs, limit=1000):
    val_pairs = val_pairs[:limit]
    a = encoder.encode([p[1] for p in val_pairs])
    b = encoder.encode([p[2] for p in val_pairs])
    return retrieval_scores(a @ b.T, [p[0] for p in val_pairs])


def tfidf_baseline(train_pairs, val_pairs, limit=1000):
    val_pairs = val_pairs[:limit]
    vec = TfidfVectorizer(token_pattern=r"[a-zа-яё0-9+#.]+", sublinear_tf=True, min_df=2)
    vec.fit([t for _, a, b in train_pairs for t in (a, b)])
    a = vec.transform([p[1] for p in val_pairs])
    b = vec.transform([p[2] for p in val_pairs])
    return retrieval_scores((a @ b.T).toarray(), [p[0] for p in val_pairs])


# ---------- main ----------

def drop_tokens(ids, rng, keep=0.7):
    """Augmentation against overfitting: every step each text sees a random 70% of its tokens."""
    kept = [t for t in ids if rng.random() < keep]
    return kept or ids[:1]


def make_batches(tokenized, sources, rng):
    """Batches never mix sources: negatives from the same kind of text are harder and more useful."""
    batches = []
    for source in set(sources):
        idx = [i for i, s in enumerate(sources) if s == source]
        rng.shuffle(idx)
        batches += [[tokenized[i] for i in idx[k:k + BATCH]] for k in range(0, len(idx) - BATCH // 2, BATCH)]
    rng.shuffle(batches)
    return batches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v2")
    ap.add_argument("--cross", action="store_true", help="add weak vacancy<->resume pairs by rare skills")
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--dropout", action="store_true", help="random token dropout while training")
    ap.add_argument("--lr", type=float, default=3e-3)
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    rng = random.Random(0)
    torch.manual_seed(0)

    posts = P.vacancy_posts()
    resumes = P.load_resumes(args.api, SCRATCH / "resumes_cache.json")
    sets = {"vacancy": P.vacancy_pairs(posts), "resume": P.resume_pairs(resumes, rng),
            "cross": P.cross_pairs(posts, resumes, rng)}
    # one split for all sets: a vacancy held out for validation is held out everywhere
    everything = [(name,) + p for name, pairs in sets.items() for p in pairs]
    train_ids = P.split([p[1:] for p in everything], rng)[0]
    train_set = {p[0] for p in train_ids}
    train, val, train_src, val_by = [], [], [], {}
    for name, pairs in sets.items():
        tr = [p for p in pairs if p[0] in train_set]
        val_by[name] = [p for p in pairs if p[0] not in train_set]
        if name != "cross" or args.cross:  # without --cross these pairs are used for validation only
            train += tr
            train_src += [name] * len(tr)
        print(f"pairs {name}: total {len(pairs)}  train {len(tr)}  val {len(val_by[name])}")

    vocab = build_vocab(train)
    tokenized = tokenize(train, vocab)
    print("vocab", len(vocab), "+", BUCKETS, "trigram buckets")

    model = Tower(len(vocab) + BUCKETS)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)

    print("baseline TF-IDF cosine:")
    base = {n: tfidf_baseline(train, v) for n, v in val_by.items() if n != "cross"}
    for n, r in base.items():
        print(f"  {n}: {r}")

    start, history, best = time.time(), [], (-1, 0, None)
    for epoch in range(1, args.epochs + 1):
        losses = []
        for batch in make_batches(tokenized, train_src, rng):
            if args.dropout:
                batch = [(drop_tokens(a, rng), drop_tokens(b, rng)) for a, b in batch]
            loss = step_loss(model, batch)
            opt.zero_grad()
            loss.backward()
            opt.step()
            losses.append(loss.item())
        enc = to_numpy_encoder(model, vocab)
        res = {n: evaluate(enc, v) for n, v in val_by.items()}
        score = np.mean([res[n]["mrr"] for n in res if n != "cross"])
        if score > best[0]:
            best = (score, epoch, enc)
        history.append({"epoch": epoch, "loss": float(np.mean(losses)), "val": res})
        short = "  ".join(f"{n} R@1 {r['recall@1']:.3f} MRR {r['mrr']:.3f}" for n, r in res.items())
        print(f"epoch {epoch:2d}  loss {np.mean(losses):.3f}  {short}  [{time.time() - start:.0f}s]", flush=True)
        if time.time() - start > args.minutes * 60:
            break

    _, best_epoch, enc = best  # keep the epoch that was best on validation
    print("best epoch", best_epoch)
    out = Path(args.out) if args.out else ROOT / "models/encoder" / args.version
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "weights.npz", emb=enc.emb, proj=enc.proj)
    json.dump(vocab, open(out / "vocab.json", "w"), ensure_ascii=False)
    json.dump({"dim": DIM, "buckets": BUCKETS, "temperature": TEMP, "batch": BATCH, "framework": "torch", "seed": 0, "cross_pairs": args.cross, "dropout": args.dropout, "best_epoch": best_epoch,
               "train_pairs": dict(Counter(train_src))},
              open(out / "config.json", "w"), indent=1)
    json.dump({"tfidf_baseline": base, "history": history, "seconds": time.time() - start},
              open(out / "train_log.json", "w"), indent=1)
    print("saved to", out)


if __name__ == "__main__":
    main()
