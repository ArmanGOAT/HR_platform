"""Collect the numbers of all trained variants into reports/experiments/encoder-<name>.json (no texts).

  python offline/train/export_report.py v1 v1 v1-cross v1-nodrop   # first argument = report name
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(name, versions):
    report = {"seed": 0, "variants": {}}
    for v in versions:
        folder = ROOT / "models/encoder" / v
        config = json.load(open(folder / "config.json"))
        log = json.load(open(folder / "train_log.json"))
        config["vocab_size"] = len(json.load(open(folder / "vocab.json")))
        config["epochs_run"] = len(log["history"])
        report["variants"][v] = {
            "config": config,
            "tfidf_baseline": log["tfidf_baseline"],
            "train_seconds": round(log["seconds"], 1),
            "epochs": [{"epoch": h["epoch"], "train_loss": h["loss"], "val": h["val"]} for h in log["history"]],
        }
    out = ROOT / f"reports/experiments/encoder-{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(report, open(out, "w"), indent=1)
    print("saved", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
