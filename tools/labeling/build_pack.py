"""Build candidate pools (keyword + BM25 + embeddings) and one HTML pack per labeler."""
import argparse
import json
import random
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

import numpy as np

METHODS = ["keyword", "bm25", "embeddings"]
SECONDS_PER_JUDGMENT = 40


# ---------- loading resumes from the gateway ----------

def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def load_resumes(api):
    ids, offset = [], 0
    while True:
        page = get_json(f"{api}/api/resumes?status=ready&language=en&limit=200&offset={offset}")
        ids += [item["id"] for item in page["items"]]
        offset += 200
        if offset >= page["total"] or not page["items"]:
            break
    resumes = []
    for resume_id in ids:
        d = get_json(f"{api}/api/resumes/{resume_id}")
        chunks = [{"section": c["section"], "text": c["text"]} for c in d["chunks"]]
        resumes.append({"id": d["id"], "skills": d["skills"], "chunks": chunks, "text": d["text"]})
    print("resumes loaded:", len(resumes))
    return resumes


# ---------- three rankers: each returns resume ids, best first ----------

def rank_keyword(vacancy_skills, resumes, depth):
    scored = []
    for r in resumes:
        score = len(set(vacancy_skills) & set(r["skills"]))
        if score > 0:
            scored.append((-score, r["id"]))  # minus: best first, ties by id
    return [resume_id for _, resume_id in sorted(scored)[:depth]]


def tokenize(text):
    text = re.sub(r"\[[A-Z]+\]", " ", text)  # drop anonymization tags
    return re.findall(r"[a-z0-9+#]+", text.lower())


def make_bm25_ranker(resumes):
    from rank_bm25 import BM25Okapi
    ids = [r["id"] for r in resumes]
    bm25 = BM25Okapi([tokenize(r["text"]) for r in resumes])  # built once

    def rank(vacancy_text, depth):
        scores = bm25.get_scores(tokenize(vacancy_text))
        best = sorted(range(len(ids)), key=lambda i: (-scores[i], ids[i]))
        return [ids[i] for i in best if scores[i] > 0][:depth]
    return rank


def normalize(vectors):
    vectors = np.asarray(vectors, dtype=float)
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


def rank_by_vectors(vacancy_vec, chunk_vecs, chunk_owner_ids, depth):
    # a resume is as good as its best chunk
    sims = normalize(chunk_vecs) @ normalize(vacancy_vec)
    best = {}
    for sim, owner in zip(sims, chunk_owner_ids):
        best[owner] = max(best.get(owner, -1.0), float(sim))
    ranked = sorted(best, key=lambda owner: (-best[owner], owner))
    return ranked[:depth]


def make_embedding_ranker(resumes, vacancies, model_name):
    from fastembed import TextEmbedding  # imported here so tests never load the model
    model = TextEmbedding(model_name=model_name)
    owners = [r["id"] for r in resumes for _ in r["chunks"]]
    chunk_texts = [c["text"] for r in resumes for c in r["chunks"]]
    chunk_vecs = np.array(list(model.embed(chunk_texts)))
    vacancy_vecs = np.array(list(model.embed([v["text"] for v in vacancies])))
    vec_by_id = {v["id"]: vec for v, vec in zip(vacancies, vacancy_vecs)}

    def rank(vacancy_id, depth):
        return rank_by_vectors(vec_by_id[vacancy_id], chunk_vecs, owners, depth)
    return rank


# ---------- pools and assignment ----------

def build_pool(rankings):
    pool = {}
    for method, ids in rankings.items():
        for rank, resume_id in enumerate(ids, start=1):
            pool.setdefault(resume_id, {})[method] = rank
    return pool


def least_loaded(labelers, load, skip=()):
    candidates = [name for name in labelers if name not in skip]
    return min(candidates, key=lambda name: load[name])  # min keeps the first on ties


def assign(vacancy_ids, pool_sizes, labelers, double_every):
    load = {name: 0 for name in labelers}
    result = {}
    for i, vacancy_id in enumerate(vacancy_ids):
        double = i % double_every == 0 and len(labelers) > 1
        chosen = []
        for _ in range(2 if double else 1):
            name = least_loaded(labelers, load, skip=chosen)
            chosen.append(name)
            load[name] += pool_sizes[vacancy_id]
        result[vacancy_id] = chosen
    return result


# ---------- output files ----------

def make_pack(labeler, send_to, pack_id, vacancies, pools, resumes_by_id, seed):
    pack_vacancies = []
    for v in vacancies:
        ids = sorted(pools[v["id"]])
        random.Random(f"{seed}:{v['id']}").shuffle(ids)  # hide ranks and methods
        candidates = [{"resume_id": rid, "chunks": resumes_by_id[rid]["chunks"]} for rid in ids]
        pack_vacancies.append({"id": v["id"], "text": v["text"], "skills": v["skills"],
                               "candidates": candidates})
    return {"pack_id": pack_id, "labeler": labeler, "send_to": send_to,
            "vacancies": pack_vacancies}


def fill_template(template, pack):
    assert template.count("__PACK__") == 1, "template must contain __PACK__ exactly once"
    # "<" as \u003c: neither "</script>" nor "<!--" can break the block, JSON.parse restores "<"
    data = json.dumps(pack, ensure_ascii=False).replace("<", "\\u003c")
    return template.replace("__PACK__", data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labelers", nargs="+", required=True)
    ap.add_argument("--send-to", default="координатору")
    ap.add_argument("--vacancies", default="data/labeling/vacancies.json")
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default="data/labeling")
    ap.add_argument("--depth", type=int, default=20)
    ap.add_argument("--double-every", type=int, default=5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    args = ap.parse_args()

    for name in args.labelers:  # names become file names
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            sys.exit(f"Bad labeler name '{name}': use only Latin letters, digits, _ and -")
    if len(args.labelers) == 1:
        print("Note: one labeler, so no vacancy is labeled twice (no kappa).")

    vacancies = json.loads(Path(args.vacancies).read_text(encoding="utf-8"))
    resumes = load_resumes(args.api)
    resumes_by_id = {r["id"]: r for r in resumes}
    bm25_rank = make_bm25_ranker(resumes)
    embedding_rank = make_embedding_ranker(resumes, vacancies, args.model)

    pools = {}
    for v in vacancies:
        pools[v["id"]] = build_pool({
            "keyword": rank_keyword(v["skills"], resumes, args.depth),
            "bm25": bm25_rank(v["text"], args.depth),
            "embeddings": embedding_rank(v["id"], args.depth),
        })
    sizes = [len(p) for p in pools.values()]
    print(f"vacancies: {len(vacancies)}, pool size avg {sum(sizes) / len(sizes):.1f}, "
          f"min {min(sizes)}, max {max(sizes)}")

    owners = assign([v["id"] for v in vacancies], {k: len(p) for k, p in pools.items()},
                    args.labelers, args.double_every)
    created = datetime.now()
    stamp = created.strftime("%Y%m%dT%H%M")
    packs = {name: f"{name}-{stamp}" for name in args.labelers}

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pool_info = {"created_at": created.isoformat(timespec="seconds"), "depth": args.depth,
                 "model": args.model, "resumes_total": len(resumes), "packs": packs,
                 "vacancies": {v["id"]: {"split": v["split"], "labelers": owners[v["id"]],
                                         "candidates": pools[v["id"]]} for v in vacancies}}
    (out / "pool.json").write_text(json.dumps(pool_info, ensure_ascii=False, indent=1),
                                   encoding="utf-8")

    template = (Path(__file__).parent / "labeling.html").read_text(encoding="utf-8")
    for name in args.labelers:
        mine = [v for v in vacancies if name in owners[v["id"]]]
        pack = make_pack(name, args.send_to, packs[name], mine, pools, resumes_by_id, args.seed)
        (out / f"razmetka_{name}.html").write_text(fill_template(template, pack),
                                                   encoding="utf-8")
        judgments = sum(len(pools[v["id"]]) for v in mine)
        hours = judgments * SECONDS_PER_JUDGMENT / 3600
        print(f"{name}: {len(mine)} vacancies, {judgments} judgments, about {hours:.1f} h")


if __name__ == "__main__":
    main()
