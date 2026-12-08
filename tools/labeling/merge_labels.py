"""Merge labels files of all labelers: agreement (kappa), conflicts and TREC qrels."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def latest_file_per_labeler(files):
    """files: list of (path, data). If a labeler sent several, keep the latest exported_at."""
    best = {}
    for path, data in files:
        name = data["labeler"]
        if name not in best or data["exported_at"] > best[name][1]["exported_at"]:
            best[name] = (path, data)
    return best


def weighted_kappa(pairs, k=3):
    """Linear weighted kappa for pairs of grades (a, b) from two raters."""
    if not pairs:
        return None
    n = len(pairs)
    count_a, count_b = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    observed = expected = 0.0
    for i in range(k):
        for j in range(k):
            w = abs(i - j) / (k - 1)
            observed += w * sum(1 for p in pairs if p == (i, j)) / n
            expected += w * (count_a[i] / n) * (count_b[j] / n)
    if expected == 0:
        return None
    return 1 - observed / expected


def merge_pair(labels_by_labeler):
    """One label: the only one, the common one, or the lower one on conflict."""
    return min(labels_by_labeler.values())


def merge(judgments):
    """judgments: {(vacancy, resume): {labeler: label}} -> (final labels, conflicts)."""
    final, conflicts = {}, []
    for (vacancy_id, resume_id), by_labeler in sorted(judgments.items()):
        final[(vacancy_id, resume_id)] = merge_pair(by_labeler)
        if len(set(by_labeler.values())) > 1:
            conflicts.append({"vacancy_id": vacancy_id, "resume_id": resume_id,
                              "labels": by_labeler})
    return final, conflicts


def collect_judgments(chosen, pool):
    """Keep only valid labels for pairs assigned to that labeler."""
    judgments, ignored = {}, Counter()
    for name, (_, data) in chosen.items():
        for item in data["labels"]:
            v, r, label = item["vacancy_id"], item["resume_id"], item["label"]
            info = pool["vacancies"].get(v)
            assigned = info is not None and name in info["labelers"] and r in info["candidates"]
            if not assigned or label not in (0, 1, 2):
                ignored[name] += 1
                continue
            judgments.setdefault((v, r), {})[name] = label
    return judgments, ignored


def print_completeness(chosen, pool, judgments):
    for name in sorted(chosen):
        assigned = sum(len(v["candidates"]) for v in pool["vacancies"].values()
                       if name in v["labelers"])
        done = sum(name in by for by in judgments.values())
        print(f"{name}: judged {done} of {assigned}")


def print_agreement(judgments):
    # raters are ordered by name, so every pair is (first labeler, second labeler)
    pairs = [tuple(by[name] for name in sorted(by)) for by in judgments.values() if len(by) == 2]
    kappa = weighted_kappa(pairs)
    if kappa is None:
        print("kappa: not available (no pairs judged by two people)")
        return
    same = sum(a == b for a, b in pairs) / len(pairs)
    print(f"weighted kappa: {kappa:.3f} on {len(pairs)} pairs, exact agreement {same:.0%}")
    if kappa < 0.6:
        print("kappa < 0.6: discuss conflicts.json together and clarify the instruction")


def write_qrels(final, pool, out):
    for split in ("dev", "test"):
        lines = sorted(f"{v} 0 {r} {label}" for (v, r), label in final.items()
                       if pool["vacancies"][v]["split"] == split)
        (out / f"qrels_{split}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        counts = Counter(line.split()[-1] for line in lines)
        print(f"{split}: {len(lines)} pairs, label 0: {counts['0']}, "
              f"1: {counts['1']}, 2: {counts['2']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="data/labeling/labels")
    ap.add_argument("--pool", default="data/labeling/pool.json")
    ap.add_argument("--out", default="data/labeling")
    args = ap.parse_args()

    pool = json.loads(Path(args.pool).read_text(encoding="utf-8"))
    files = [(p, json.loads(p.read_text(encoding="utf-8")))
             for p in sorted(Path(args.labels).glob("*.json"))]
    if not files:
        sys.exit(f"No labels files in {args.labels}: put the received labels_<name>.json files there")
    chosen = latest_file_per_labeler(files)
    if len(chosen) < len(files):
        print(f"Note: {len(files)} files, {len(chosen)} labelers; the latest file of each is used")
    for name, (path, data) in chosen.items():
        if data["pack_id"] != pool["packs"].get(name):
            print(f"WARNING: {path.name} has another pack_id than pool.json (pack rebuilt?)")

    judgments, ignored = collect_judgments(chosen, pool)
    for name, count in ignored.items():
        print(f"{name}: ignored {count} labels (not assigned or invalid)")
    print_completeness(chosen, pool, judgments)
    print_agreement(judgments)

    final, conflicts = merge(judgments)
    out = Path(args.out)
    (out / "conflicts.json").write_text(json.dumps(conflicts, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    print("conflicts:", len(conflicts))
    write_qrels(final, pool, out)


if __name__ == "__main__":
    main()
