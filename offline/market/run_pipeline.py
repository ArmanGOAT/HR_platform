"""Market radar pipeline, one command, safe to re-run (tables are truncated and reloaded):

    python offline/market/run_pipeline.py              # clean -> parse -> aggregate -> forecast -> Postgres
    python offline/market/run_pipeline.py --no-db      # everything except the Postgres load

Needs the collected posts in data/market/raw/ and (for supply) the running docker compose stack.
Results: reports/experiments/market-*.md, tables in Postgres (offline/market/market_tables.sql).
"""
from __future__ import annotations

import argparse
import collections
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aggregate
import clean
import db
import forecast
import parse
import reports
import role_models
from external import collect_all, experiments as external_experiments

VERSION = "v1"


def parse_vacancies(posts):
    """Skills, level, format, language by rules; role = the channel's own hashtag when it names exactly
    one profession, else the best role model (hashtags are cut out of its input)."""
    experiments = role_models.run_experiments(posts)
    best_predict = experiments[0][experiments[1]][2]
    texts = [parse.text_without_hashtags(p["text"]) for p in posts]
    model_roles = best_predict(texts)
    vacancies = []
    for p, model_role in zip(posts, model_roles):
        tag_role = parse.hashtag_role(p["hashtags"])
        v = parse.parse_rules(p["text"], p["hashtags"])
        v.update({"id": f"{p['channel']}:{p['id']}", "channel": p["channel"], "posted_at": p["date"][:10],
                  "year": int(p["date"][:4]), "quarter": aggregate.quarter_of(p["date"]),
                  "role": tag_role or parse.ROLES[model_role], "role_source": "hashtag" if tag_role else "model"})
        vacancies.append(v)
    return vacancies, experiments


def external_meta(rows):
    """external_<source> = "rows|first period|last period" (not source_*: the gateway would show it as a Telegram channel)."""
    out = {}
    for source in sorted({r[0] for r in rows}):
        periods = sorted(r[2] for r in rows if r[0] == source and r[2][:1].isdigit())
        out[f"external_{source}"] = f"{sum(r[0] == source for r in rows)}|{periods[0] if periods else 'now'}|{periods[-1] if periods else 'now'}"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-db", action="store_true", help="do not read resumes from / write tables to Postgres")
    args = ap.parse_args()

    posts, clean_steps = clean.main()
    vacancies, experiments = parse_vacancies(posts)
    print("roles:", dict(collections.Counter(v["role"] for v in vacancies)))
    print("role source:", dict(collections.Counter(v["role_source"] for v in vacancies)))

    resumes = [] if args.no_db else db.read_resumes()
    print(f"resumes (ready, one per person): {len(resumes)}")

    vac_y = aggregate.count_items(vacancies, lambda v: str(v["year"]))
    vac_q = aggregate.count_items(vacancies, lambda v: v["quarter"])
    res_y = aggregate.count_resumes(resumes, lambda r: r["date"][:4])
    res_q = aggregate.count_resumes(resumes, lambda r: aggregate.quarter_of(r["date"]))
    yearly = aggregate.build_table(vac_y, res_y, 2018)
    quarterly = aggregate.build_table(vac_q, res_q, 2018)
    neighbors = aggregate.skill_neighbors(vacancies, 2026)

    result = forecast.run(yearly)
    reports.write_cleaning(clean_steps)
    reports.write_role_parser(experiments, vacancies, posts)
    reports.write_forecast(result, yearly)
    reports.print_summary(vacancies, yearly, result)
    external_rows, _ = collect_all.collect()          # open data, cached in data/market/external/
    external_experiments.run(yearly, external_rows)

    if args.no_db:
        return
    vac_cols = ["id", "channel", "posted_at", "year", "quarter", "language", "role", "role_source", "level",
                "work_format", "skills"]
    agg_cols = ["demand", "total", "share", "growth", "supply", "supply_share", "gap_index"]
    sources = collections.Counter(v["channel"] for v in vacancies)
    meta = {"updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "version": VERSION, "parser": "vacancy-parser " + experiments[1], "forecast_model": result["best"],
            "vacancies": str(len(vacancies)), "resumes": str(len(resumes)),
            "last_post": max(v["posted_at"] for v in vacancies),
            **{f"source_{c}": f"{n}|{min(v['posted_at'] for v in vacancies if v['channel'] == c)[:7]}|"
                              f"{max(v['posted_at'] for v in vacancies if v['channel'] == c)[:7]}"
               for c, n in sources.items()},
            **external_meta(external_rows)}
    db.reload({
        "vacancies": (vac_cols, [[v[c] for c in vac_cols] for v in vacancies]),
        "market_quarterly": (["quarter", "kind", "name"] + agg_cols,
                             [[r["period"], r["kind"], r["name"]] + [r[c] for c in agg_cols] for r in quarterly]),
        "market_yearly": (["year", "kind", "name"] + agg_cols,
                          [[r["period"], r["kind"], r["name"]] + [r[c] for c in agg_cols] for r in yearly]),
        "market_forecast": (["kind", "name", "year", "share", "low", "high", "share_now", "model", "version",
                             "backtest_mae"],
                            [[f["kind"], f["name"], f["year"], f["share"], f["low"], f["high"], f["share_now"],
                              f["model"], VERSION, f["backtest_mae"]] for f in result["forecast"]]),
        "skill_neighbors": (["skill", "neighbor", "similarity", "year"],
                            [[n["skill"], n["neighbor"], n["similarity"], n["year"]] for n in neighbors]),
        "market_external": (["source", "series", "period", "value"], [list(r) for r in external_rows]),
        "market_meta": (["key", "value"], [[k, v] for k, v in meta.items()]),
    })
    print("Postgres tables reloaded")


if __name__ == "__main__":
    main()
