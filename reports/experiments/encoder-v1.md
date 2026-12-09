# Encoder v1 (own contrastive model, from scratch)

Numpy only (torch did not install: the download stalled), manual gradients, seed 0.
Model: word vocab (26.5k words, min count 3) + 20k hashed char-trigram buckets for unknown words,
dim 128, mean pooling, one linear layer, L2 norm. InfoNCE, in-batch negatives (batch 256), temperature 0.05, Adam lr 3e-3.
Pairs without any human labels; validation = 10% of documents held out (split by vacancy / resume id).
Metric: for every a, rank all b of the validation set (same-resume candidates are not counted as errors).
Machine-readable numbers: `encoder-v1.json`.

| Pairs | train | val |
|---|---|---|
| vacancy: title+topic tags <-> body | 8272 | 914 |
| resume: chunk <-> other chunk of the same resume | 5376 | 624 |
| cross (weak): vacancy <-> resume chunk with best rare-skill overlap | 6449 (only v1-cross) | 718 |

Results at the best epoch (by mean MRR of vacancy+resume), val set of that type:

| Variant | vacancy R@1 / MRR | resume R@1 / MRR | cross R@1 / MRR | best epoch | train time |
|---|---|---|---|---|---|
| TF-IDF cosine (baseline) | 0.111 / 0.201 | 0.080 / 0.106 | - | - | - |
| v1 (token dropout 30%) | 0.444 / 0.543 | 0.111 / 0.149 | 0.032 / 0.063 | 16 of 40 | 421 s |
| v1-nodrop | 0.430 / 0.526 | 0.096 / 0.126 | 0.021 / 0.052 | 5 of 25 | 365 s |
| v1-cross (with weak pairs) | 0.416 / 0.520 | 0.107 / 0.147 | 0.281 / 0.339 | 8 of 40 | 739 s |

Train loss at the best epoch: v1 0.50, v1-nodrop 0.30, v1-cross 0.94 (it falls to ~0.15-0.4 later: overfitting, so the best epoch is kept).

Reading:
- The encoder clearly beats TF-IDF on vacancy title<->body (4x R@1). On resume chunk<->chunk the gain is small (R@10 0.21 vs 0.14); a resume's chunks differ a lot, and there are only ~1000 resumes.
- Token dropout helps a little. Cross pairs teach the vacancy->resume direction (cross R@1 0.03 -> 0.28) but this is measured against the same skill-overlap heuristic, so it is circular: only the final human-labelled evaluation can tell if v1-cross is better for real search. v1 is the default version.
- Not compared with torch outputs (torch was not used; the serving module is the training module's forward pass).
- Index: 1056 resumes, 5003 chunks, built in 0.2 s.
