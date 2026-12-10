# Learning-to-rank (pairwise) for search

Ranker `ltr` in the search service, the default since the final decision (`serving.json`: `ranker: ltr`). Two variants: with all 6 features, and without the encoder feature (5 features). The served `models/ltr/weights.json` is the variant WITHOUT the encoder (it passes the name-swap gate); the 6-feature weights are kept in `models/ltr/weights-with-encoder.json`. The ranker uses exactly the features named in the weights file (`python offline/eval/train_ltr.py --drop encoder` saves the 5-feature one). Code: `services/search/app/rankers/ltr.py` (features and scoring), `offline/eval/train_ltr.py` (training and evaluation), weights in `models/ltr/weights.json`.

## Idea

Labels 0/1/2 are used as an order inside one vacancy, not as classes. For two candidates a and b of the same vacancy with label_a > label_b we learn weights w so that `w . (x_a - x_b) > 0` (logistic regression on feature differences, no intercept, C = 1, RankSVM-style). Each vacancy was labeled by one person, and labelers differ in strictness (weighted kappa 0.49). Pairs are formed only inside a vacancy, so a strict or a lenient labeler shifts all labels of that vacancy together and the difference between two candidates stays the same. 3829 pairs from 39 vacancies.

Features (6, standardised): matched skills, coverage (matched / vacancy skills), missing skills, BM25 and encoder cosine (each min-max normalised inside the vacancy's candidate set), log(1 + number of resume chunks). Candidates: union of the top-100 of keyword, BM25 and encoder. Features are computed by one function used by both training (internal `POST /features`, numbers only, not proxied by the gateway) and serving.

## Result: 5-fold cross-validation by vacancy

Folds split vacancies (a vacancy is never in train and test together). All 39 labeled vacancies (dev + test, repost `uzdev_jobs:7662` excluded, OCR resumes dropped). Every ranker ranks the same candidate set of the same vacancy; top 50 are scored. p95 is the service `took_ms` (top_k 100).

All 39 vacancies:

| ranker | Recall@50 | nDCG@10 | judged@10 | p95 ms |
|---|---|---|---|---|
| keyword | 0.665 | 0.680 | 0.99 | 15 |
| bm25 | 0.541 | 0.372 | 0.46 | 24 |
| encoder | 0.337 | 0.222 | 0.28 | 29 |
| hybrid | 0.581 | 0.436 | 0.53 | 44 |
| ltr with encoder | 0.718 | 0.566 | 0.72 | 50 |
| **ltr without encoder (served)** | **0.722** | 0.565 | 0.74 | 47 |

Without Nozima's vacancies (28):

| ranker | Recall@50 | nDCG@10 | judged@10 |
|---|---|---|---|
| keyword | 0.650 | 0.622 | 0.99 |
| bm25 | 0.532 | 0.347 | 0.45 |
| encoder | 0.356 | 0.236 | 0.31 |
| hybrid | 0.585 | 0.428 | 0.55 |
| ltr with encoder | 0.704 | 0.530 | 0.73 |
| **ltr without encoder (served)** | **0.709** | 0.532 | 0.74 |

LTR has the best Recall@50 and is far above hybrid on nDCG@10 (0.566 vs 0.436), but keyword has higher nDCG@10 (0.680, flattered by pool bias: it built the pool). Recall@50 is our main metric (DESIGN_DOC), so the default is ltr without the encoder feature, which also passes the name-swap gate.

## Learned weights (final models on all 39 vacancies, standardised features)

| feature | with encoder | without encoder (served) |
|---|---|---|
| coverage | 0.559 | 0.586 |
| encoder | 0.183 | - |
| bm25 | 0.172 | 0.235 |
| matched | 0.121 | 0.092 |
| log_chunks | -0.109 | -0.076 |
| missing | -0.073 | -0.055 |

Quality is the same without the encoder (nDCG@10 0.565 vs 0.566): BM25 takes over its weight. The share of the vacancy's skills that the resume covers matters most; encoder and BM25 add a smaller, similar amount; resumes with many chunks (long) are slightly penalised.

## Fairness: name swap (31 test vacancies, 6 names)

| ranker | mean place change | max | top-20 kept |
|---|---|---|---|
| keyword | 0.00 | 0 | 1.000 |
| ltr with encoder | 1.45 | 233 | 0.958 |
| ltr without encoder (served) | 0.19 | 3 | 0.995 |

The encoder feature caused the movement; without it ltr is below BM25 alone (0.55). Details: `fairness-name-swap.md`.

## Caveats

- This is cross-validation on all labeled vacancies, not the earlier held-out test (31 vacancies) of `search-eval.md`; the numbers are not directly comparable with that table (keyword here: 0.680 on 39 vs 0.637 on 31), and the final model was fitted on all 39 vacancies.
- Pool bias: the labeling pool came from keyword, BM25 and MiniLM. Keyword has judged@10 0.99, LTR 0.72: about a quarter of the LTR top-10 was never judged and counts as not relevant, so LTR is under-estimated relative to keyword. The keyword vs LTR gap on nDCG@10 cannot be separated from this bias.
- Small data: 39 vacancies, 3829 pairs, 6 features; fold-to-fold variation is large and differences of a few points are not reliable. C was not tuned.
- Labeler noise remains (kappa 0.49); pairwise training removes the per-vacancy offset but not disagreement about which candidate is better.
- "Without Nozima" removes her vacancies from the evaluation only; the folds' models were still trained with them.
