# Search evaluation on human labels

Qrels: `data/labeling/qrels_dev.txt` (8 vacancies, 208 judgments) and `qrels_test.txt` (31 vacancies evaluated, `uzdev_jobs:7662` excluded as a repost). Labels 0/1/2; relevant = label >= 1; nDCG gain 2^label - 1; unjudged = not relevant. Resumes read by OCR were not in the labeling pool, so they are removed from every ranking. Every ranker is asked for top 100, OCR resumes are dropped, the list is cut to 50. p95 is the service `took_ms` over vacancies (top_k 100).

Label distribution (0/1/2): dev 47/116/45, test 201/485/126.

## Dev tuning (8 vacancies; nothing was tuned on test)

Hybrid nDCG@10 by `hybrid_alpha` (alpha = weight of BM25):

| encoder | 0.2 | 0.35 | 0.5 | 0.65 | 0.8 | encoder alone nDCG@10 |
|---|---|---|---|---|---|---|
| v1 | 0.214 | 0.273 | 0.352 | 0.335 | 0.323 | 0.186 |
| v1-cross | 0.230 | 0.264 | 0.336 | 0.338 | 0.280 | 0.165 |
| v2 | 0.244 | 0.336 | 0.403 | 0.396 | 0.361 | 0.166 |
| v2-rank (trained on dev labels: in-sample, not comparable) | 0.292 | 0.355 | 0.446 | 0.434 | 0.354 | 0.214 |

Reference on dev: keyword nDCG@10 0.727 (Recall@50 0.585), BM25 0.281.

Chosen on dev nDCG@10 among v1, v1-cross, v2: **encoder_version v2, hybrid_alpha 0.5** (0.403). `v2-rank` (RankNet fine-tune of v2 on the 8 dev vacancies) scores higher on dev, but it saw those labels, so that number is in-sample; it was still run on test as an extra row.

## Final test (config: v2, alpha 0.5)

All 31 vacancies:

| ranker | vacancies | Recall@50 | nDCG@10 | judged@10 | p95 ms |
|---|---|---|---|---|---|
| keyword | 31 | 0.613 | 0.637 | 0.95 | 16 |
| bm25 | 31 | 0.523 | 0.374 | 0.47 | 25 |
| encoder | 31 | 0.317 | 0.221 | 0.28 | 24 |
| hybrid | 31 | 0.548 | 0.417 | 0.52 | 37 |
| encoder (v2-rank) | 31 | 0.318 | 0.219 | 0.28 | 29 |
| hybrid (v2-rank) | 31 | 0.545 | 0.416 | 0.53 | 48 |
| keyword (pooled baseline) | 31 | 0.663 | 0.662 | 0.99 | 1 |
| bm25 (pooled baseline) | 31 | 0.613 | 0.566 | 0.97 | 51 |
| embeddings-minilm (pooled baseline) | 31 | 0.656 | 0.690 | 1.00 | 35 |

## Without Nozima's vacancies (23 vacancies; robustness)

One labeler gave label 1 to 89% of her pairs and the same label to all candidates in 3 vacancies.

| ranker | vacancies | Recall@50 | nDCG@10 | judged@10 | p95 ms |
|---|---|---|---|---|---|
| keyword | 23 | 0.605 | 0.579 | 0.95 | 16 |
| bm25 | 23 | 0.532 | 0.353 | 0.48 | 25 |
| encoder | 23 | 0.322 | 0.219 | 0.30 | 39 |
| hybrid | 23 | 0.551 | 0.405 | 0.56 | 41 |
| encoder (v2-rank) | 23 | 0.323 | 0.219 | 0.30 | 23 |
| hybrid (v2-rank) | 23 | 0.552 | 0.401 | 0.55 | 42 |
| keyword (pooled baseline) | 23 | 0.667 | 0.610 | 0.99 | 2 |
| bm25 (pooled baseline) | 23 | 0.634 | 0.534 | 0.98 | 46 |
| embeddings-minilm (pooled baseline) | 23 | 0.694 | 0.650 | 1.00 | 30 |

## Limitations

- Labeler agreement: weighted kappa 0.486 on 203 double-labeled pairs, below the 0.6 target. Conflicts were resolved by the lower label. Absolute numbers are noisy; differences of a few points are not reliable.
- Pool bias: the labeling pool was built from keyword, BM25 and MiniLM top results. These pooled methods have judged@10 of 0.97-1.00; the own encoder has 0.28 and hybrid 0.52, i.e. most of their top-10 was never judged and counts as not relevant. The encoder and hybrid are therefore under-estimated, the keyword/BM25/MiniLM rows over-estimated relative to them. The keyword vs encoder gap is mostly this bias plus real quality; it cannot be separated with these labels.
- Small sets: 8 dev and 31 test vacancies. Dropping OCR resumes shortens some lists below 50.
- Keyword stays the default ranker: it is the best service ranker on dev and on test by nDCG@10 (the MiniLM baseline, which is not served, is higher on test, 0.690, but it also built the pool). Hybrid and encoder do not win on test, so serving.json kept `ranker: keyword` at this stage; it was later replaced by `ltr` (see search-ltr.md).
- v2-rank adds nothing on test (hybrid 0.416 vs 0.417): 8 vacancies are too few to fine-tune on.
