# Own text encoder (contrastive, trained from scratch)

No pretrained weights. Version v1 is numpy only (hand-written gradients, ~7 minutes on CPU); version v2 is PyTorch (see below) and is the one served.

## Pairs (no human labels; data/labeling is never read)
- vacancy posts (11.6k raw, resume posts skipped): (topic hashtags + first line) <-> rest of the text;
- resumes (1056 English, ready): a chunk <-> another chunk of the same resume (6 pairs per resume);
- optional weak "cross" pairs: vacancy <-> resume chunk with the highest rare-skill overlap (skills from configs/skills.json, weight 1/document-frequency). Used only by the variant `v1-cross`.
10% of documents are held out for validation (split by document id, so there is no leakage).

## Model and loss
Text -> lowercase words (c++, c#, .net kept) -> vocab ids; unknown words -> hashed char trigrams -> mean of embeddings (dim 128) -> linear layer -> L2 norm.
Loss: symmetric InfoNCE with in-batch negatives, temperature 0.05, batch 256 (batches never mix pair types), Adam, token dropout 30%. Gradients are written by hand in `train_encoder.py`. The best epoch on validation is kept.

## Results (validation, MRR; details in reports/experiments/encoder-v1.md)
| | vacancy title<->body | resume chunk<->chunk |
|---|---|---|
| TF-IDF cosine | 0.201 | 0.106 |
| encoder v1 | 0.543 | 0.149 |

## Commands
```
python offline/train/train_encoder.py --version v1 --dropout --epochs 40      # needs the gateway on :8000 for resumes
python offline/train/train_encoder.py --version v1-cross --cross --dropout     # variant with weak pairs
python offline/build_index/build_index.py --version v1                        # index.npz next to the weights
python offline/train/export_report.py v1 v1-cross v1-nodrop                   # reports/experiments/encoder-v1.json
```
Artifacts go to `models/encoder/<version>/` (weights.npz, vocab.json, config.json, train_log.json, index.npz). `/models/` is in .gitignore (artifacts live in MinIO).

## Serving
`encoder_numpy.load(path).encode(texts)` returns normalised vectors; `build_index.search(encoder, index, query)` gives a resume score = max cosine over its chunks. The search service loads the weights through `hr_core/encoder.py` (numpy only); it builds the chunk vectors itself at start and on reload.

## v2: PyTorch version (served: `encoder_version` v2 in `configs/serving.json`)
train_encoder.py is now PyTorch (same model and results as the numpy v1, 8x faster); it exports the same npz/json format, so hr_core.encoder loads it unchanged.
`python offline/train/train_encoder.py --version v2 --dropout --epochs 40` (use the venv with torch).
Ranking fine-tune on human labels (dev vacancies only): `python offline/train/finetune_rank.py --qrels <qrels.txt> --base v2 --out v2-rank`, then `build_index.py --version v2-rank`.
`export_report.py <report-name> <versions...>` writes reports/experiments/encoder-<name>.json.

## Results
- v2 (PyTorch) vs v1 (numpy): vacancy title<->body MRR 0.548 vs 0.543, resume chunk<->chunk 0.162 vs 0.149 (TF-IDF 0.201 / 0.106); the difference is within noise, training takes 50 s instead of 421 s. Details: `encoder-v1.md`, `encoder-v2.md`.
- On human labels the encoder alone is the weakest ranker (test nDCG@10 0.221, Recall@50 0.317, with a pool bias, see `search-eval.md`); `v2-rank` (RankNet on the 8 dev vacancies) adds nothing on test.
- The encoder is sensitive to inserted names (name-swap mean place change 21.66), so the served `ltr` does not use it as a feature (`fairness-name-swap.md`).
- Models in `models/encoder/`: `v1`, `v1-cross`, `v1-nodrop`, `v2`, `v2-rank` (not in git).
