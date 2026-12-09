"""Step 2b: three role parsers, compared on one time split.

Labels are free: the direction hashtags of @uzdev_jobs (parse.HASHTAG_ROLE). The hashtags are cut out of
the text, so the models must read the text itself.
Split by time (DESIGN_DOC, part III, 28): train <= 2024, pick the model on 2025, final test on 2026.

    a) keyword dictionary            (no training)
    b) TF-IDF + logistic regression  (classical ML)
    c) small neural network written in numpy: TF-IDF -> hidden layer -> softmax
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

from parse import ROLES, hashtag_role, keyword_role, text_without_hashtags


class Tfidf:
    """Words (1-2) + character n-grams: the posts mix ru, uz and en, char n-grams survive word forms."""

    def __init__(self):
        self.words = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=20000, sublinear_tf=True)
        self.chars = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=20000,
                                     sublinear_tf=True)

    def fit_transform(self, texts):
        return hstack([self.words.fit_transform(texts), self.chars.fit_transform(texts)]).tocsr()

    def transform(self, texts):
        return hstack([self.words.transform(texts), self.chars.transform(texts)]).tocsr()


class NumpyMLP:
    """One hidden layer (ReLU), softmax, Adam, L2. Early stopping on a validation set."""

    def __init__(self, hidden=128, lr=2e-3, l2=1e-5, epochs=25, batch=64, seed=0):
        self.hidden, self.lr, self.l2, self.epochs, self.batch = hidden, lr, l2, epochs, batch
        self.rng = np.random.default_rng(seed)

    def _forward(self, X):
        h = np.maximum(X @ self.W1 + self.b1, 0)
        z = h @ self.W2 + self.b2
        z -= z.max(axis=1, keepdims=True)
        p = np.exp(z)
        return h, p / p.sum(axis=1, keepdims=True)

    def fit(self, X, y, X_val=None, y_val=None):
        n, d = X.shape
        k = len(ROLES)
        self.W1 = self.rng.normal(0, np.sqrt(2 / d), (d, self.hidden))
        self.b1 = np.zeros(self.hidden)
        self.W2 = self.rng.normal(0, np.sqrt(2 / self.hidden), (self.hidden, k))
        self.b2 = np.zeros(k)
        params = [self.W1, self.b1, self.W2, self.b2]
        m = [np.zeros_like(p) for p in params]
        v = [np.zeros_like(p) for p in params]
        # classes are very unbalanced: weight the loss by inverse class frequency
        counts = np.bincount(y, minlength=k) + 1
        weight = (n / (k * counts)) ** 0.5
        best, best_params, step = -1.0, None, 0
        for _ in range(self.epochs):
            order = self.rng.permutation(n)
            for i in range(0, n, self.batch):
                idx = order[i:i + self.batch]
                xb, yb = X[idx], y[idx]
                h, p = self._forward(xb)
                g = p.copy()
                g[np.arange(len(idx)), yb] -= 1
                g *= weight[yb][:, None] / len(idx)
                dW2 = h.T @ g + self.l2 * self.W2
                db2 = g.sum(axis=0)
                dh = (g @ self.W2.T) * (h > 0)
                dW1 = np.asarray(xb.T @ dh) + self.l2 * self.W1
                db1 = dh.sum(axis=0)
                step += 1
                for j, (param, grad) in enumerate(zip(params, [dW1, db1, dW2, db2])):
                    m[j] = 0.9 * m[j] + 0.1 * grad
                    v[j] = 0.999 * v[j] + 0.001 * grad ** 2
                    param -= self.lr * (m[j] / (1 - 0.9 ** step)) / (np.sqrt(v[j] / (1 - 0.999 ** step)) + 1e-8)
            if X_val is not None:
                score = f1_score(y_val, self.predict(X_val), average="macro")
                if score > best:
                    best, best_params = score, [p.copy() for p in params]
        if best_params:
            self.W1, self.b1, self.W2, self.b2 = best_params
        return self

    def predict(self, X):
        return self._forward(X)[1].argmax(axis=1)


def labelled(posts):
    """(text without hashtags, role index, year) for posts whose hashtags name exactly one role."""
    rows = []
    for p in posts:
        role = hashtag_role(p["hashtags"])
        if role:
            rows.append((text_without_hashtags(p["text"]), ROLES.index(role), int(p["date"][:4]), p))
    return rows


def split(rows):
    train = [r for r in rows if r[2] <= 2024]
    val = [r for r in rows if r[2] == 2025]
    test = [r for r in rows if r[2] == 2026]
    return train, val, test


def scores(y, pred):
    return {"macro_f1": f1_score(y, pred, average="macro", labels=range(len(ROLES)), zero_division=0),
            "accuracy": accuracy_score(y, pred)}


def run_experiments(posts):
    """Returns (results table, per-class report text, name of the best model, fitted predictor)."""
    rows = labelled(posts)
    train, val, test = split(rows)
    ytr, yva, yte = (np.array([r[1] for r in s]) for s in (train, val, test))
    tf = Tfidf()
    Xtr = tf.fit_transform([r[0] for r in train])
    Xva = tf.transform([r[0] for r in val])
    Xte = tf.transform([r[0] for r in test])

    out = {}  # name -> (val scores, test scores, predict function on texts)
    kw = lambda texts: np.array([ROLES.index(keyword_role(t)) for t in texts])
    out["a_keywords"] = (scores(yva, kw([r[0] for r in val])), scores(yte, kw([r[0] for r in test])), kw)

    best_c, best_f1 = 1, -1
    for c in (1, 3, 10, 30):  # regularisation picked on 2025
        lr = LogisticRegression(C=c, max_iter=2000, class_weight="balanced").fit(Xtr, ytr)
        f1 = f1_score(yva, lr.predict(Xva), average="macro")
        if f1 > best_f1:
            best_c, best_f1, best_lr = c, f1, lr
    out[f"b_tfidf_logreg(C={best_c})"] = (scores(yva, best_lr.predict(Xva)), scores(yte, best_lr.predict(Xte)),
                                          lambda texts: best_lr.predict(tf.transform(texts)))

    mlp = NumpyMLP().fit(Xtr, ytr, Xva, yva)
    out["c_numpy_mlp"] = (scores(yva, mlp.predict(Xva)), scores(yte, mlp.predict(Xte)),
                          lambda texts: mlp.predict(tf.transform(texts)))

    best = max(out, key=lambda n: out[n][0]["macro_f1"])
    sizes = {"train": len(train), "val": len(val), "test": len(test), "all_labelled": len(rows)}
    return out, best, sizes, (test, yte)
