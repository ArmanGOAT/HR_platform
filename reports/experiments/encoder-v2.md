# Encoder v2 (PyTorch) vs v1 (numpy)

Same model, pairs, split, loss and validation as v1 (see encoder-v1.md); only the implementation changed:
nn.EmbeddingBag (mean) + nn.Linear + L2 norm, InfoNCE through F.cross_entropy, autograd, Adam lr 3e-3,
batch 256, temperature 0.05, token dropout 30%, seed 0, best epoch kept. Numbers: encoder-v2.json.

| Model | vacancy R@1 / MRR | resume R@1 / MRR | best epoch | train time |
|---|---|---|---|---|
| TF-IDF cosine | 0.111 / 0.201 | 0.080 / 0.106 | - | - |
| v1 numpy (dropout) | 0.444 / 0.543 | 0.111 / 0.149 | 16 | 421 s |
| v2 torch (dropout) | 0.454 / 0.548 | 0.119 / 0.162 | 16 | 50 s (40 epochs) |

Differences between v1 and v2 are within noise (about 100 val resumes); torch is 8x faster.
Export is in the v1 format (weights.npz: emb, proj; vocab.json; config.json). Max abs difference numpy inference vs torch on 100 texts: 3e-8.
Index: 1056 resumes, 5003 chunks (models/encoder/v2/index.npz).

## Fine-tuning on human labels
offline/train/finetune_rank.py (RankNet on dev vacancies only, score of a resume = max cosine over chunks) saves models/encoder/v2-rank/.
It was tested only for "does it run" on a FAKE qrels file with random labels (8 dev vacancies, 208 judgments, 3 epochs: ranking loss 1.60 -> 1.18).
These numbers mean nothing; the real qrels were not read.
