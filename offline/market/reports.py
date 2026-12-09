"""Writes reports/experiments/market-*.md and prints the final summary. Never prints post text."""
from __future__ import annotations

import collections
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score

import parse
from forecast import MODELS, VALID_YEARS

OUT = Path(__file__).resolve().parents[2] / "reports" / "experiments"
NOTE_2026 = "2026 runs to early December (the last post is from December), so its share is almost a full year."


def save_json(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=1))


def pct(x):
    return "-" if x is None or x != x else f"{100 * x:.1f}%"


def pp(x):
    return f"{100 * x:.2f}"


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def write_cleaning(steps):
    rows = [(label, n, years) for label, n, years in steps]
    text = ("# Market radar: cleaning of the raw posts\n\n"
            "Script: `offline/market/clean.py`. Count after each step (posts from both channels).\n\n"
            + table(["step", "left", "per year"], rows) + "\n\n"
            "- `@itmarket_uz` carries vacancies and resumes; its own hashtags (#vacancy, #резюме ...) decide. "
            "Resume posts and posts without a vacancy hashtag are dropped there.\n"
            "- `@uzdev_jobs`: a post is dropped if it looks like a job seeker, a course/event/ad without any "
            "vacancy words, or has neither vacancy words nor hashtags.\n"
            "- Duplicates: exact (hash of the normalised text without hashtags and contact placeholders, across "
            "both channels) and near (Jaccard > 0.8 of 5-word shingles, within one channel); the earliest post stays.\n"
            "- Not checked by hand: the DESIGN_DOC asks for ~200 manually labelled posts to measure the "
            "vacancy filter (target 0.9). That still has to be done.\n")
    (OUT / "market-cleaning.md").write_text(text)
    save_json("market-cleaning.json", [{"step": label, "left": n, "per_year": years} for label, n, years in steps])


def level_format_check(posts):
    """Sanity check of the level / format rules against the channel's own hashtags (tags cut out of the text)."""
    tag_level = {"intern": "intern", "junior": "junior", "middle": "middle", "senior": "senior",
                 "lead": "lead", "teamlead": "lead"}
    ok = n = 0
    remote_n = remote_ok = 0
    for p in posts:
        tags = {h.lstrip("#").lower() for h in p["hashtags"]}
        levels = {tag_level[t] for t in tags if t in tag_level}
        stripped = parse.text_without_hashtags(p["text"])
        if len(levels) == 1:
            n += 1
            ok += parse.parse_level(stripped) == next(iter(levels))
        if tags & {"remote", "удаленно"}:
            remote_n += 1
            remote_ok += parse.parse_format(stripped) in ("remote", "hybrid")
    return n, ok, remote_n, remote_ok


def write_role_parser(experiments, vacancies, posts):
    out, best, sizes, (test, yte) = experiments
    rows = [(name, f"{v['macro_f1']:.3f}", f"{v['accuracy']:.3f}", f"{t['macro_f1']:.3f}", f"{t['accuracy']:.3f}")
            for name, (v, t, _) in out.items()]
    pred = out[best][2]([r[0] for r in test])
    f1s = f1_score(yte, pred, average=None, labels=range(len(parse.ROLES)), zero_division=0)
    support = np.bincount(yte, minlength=len(parse.ROLES))
    class_rows = [(r, int(support[i]), f"{f1s[i]:.2f}") for i, r in enumerate(parse.ROLES)]
    kw_pred = out["a_keywords"][2]([r[0] for r in test])
    kw_f1 = f1_score(yte, kw_pred, average=None, labels=range(len(parse.ROLES)), zero_division=0)
    class_rows = [c + (f"{kw_f1[i]:.2f}",) for i, c in enumerate(class_rows)]
    n_lv, ok_lv, n_rm, ok_rm = level_format_check(posts)
    source = collections.Counter(v["role_source"] for v in vacancies)
    roles = collections.Counter(v["role"] for v in vacancies)
    text = f"""# Market radar: role parser, three experiments

Script: `offline/market/role_models.py` (run by `run_pipeline.py`). Task: the profession of a vacancy post
(10 roles) from its text.

**Free labels.** The direction hashtags of `@uzdev_jobs` (`#frontend`, `#qa`, `#дизайнер` ...; list in `parse.HASHTAG_ROLE`).
Stack hashtags (`#php`, `#python`) are not labels: they are skills. A post is labelled only when its hashtags
name exactly one role. **Hashtags are cut out of the text** the models read. Labelled posts: {sizes['all_labelled']} of {len(vacancies)} clean posts.

**Split by time** (DESIGN_DOC part III, 28): train = posts up to 2024 ({sizes['train']}), choose the model and
its regularisation on 2025 ({sizes['val']}), final test on 2026 ({sizes['test']}). Duplicates were removed before the split.

| model | macro-F1 2025 (val) | accuracy 2025 | macro-F1 2026 (test) | accuracy 2026 |
|---|---|---|---|---|
""" + "\n".join("| " + " | ".join(r) + " |" for r in rows) + f"""

- a) keyword dictionary: regular expressions per role, the role with most distinct hits (`parse.ROLE_KEYWORDS`), no training.
- b) TF-IDF (words 1-2 + character 3-5-grams) + logistic regression, balanced class weights, C chosen on 2025.
- c) own neural network in numpy: the same TF-IDF -> 128 ReLU units -> softmax, Adam, L2, loss weighted
  by class frequency, the epoch is chosen on 2025.

Best on 2025 (the choosing year): **{best}**. The two trained models are within about one point of each other on 2026
(the test set has only {sizes['test']} posts, so a gap of 0.01 is noise); both are far above the dictionary.

Per-role F1 of the best model on 2026 (dictionary for comparison):

""" + table(["role", "posts in test", "F1 best", "F1 dictionary"], class_rows) + f"""

**What is used for the final roles.** A post whose hashtags name exactly one role gets that role (it is the
channel's own label: {source['hashtag']} posts). All other posts ({source['model']}, including all of `@itmarket_uz`,
which has no direction hashtags) get the best model's prediction. The model was fitted on posts up to 2024 and is not refitted.

Final distribution of roles over all clean posts: {dict(roles.most_common())}.

**Level and format rules** (regular expressions, `parse.py`), checked against hashtags with the tag cut out:
level equals the single level hashtag in {ok_lv} of {n_lv} posts ({pct(ok_lv / n_lv if n_lv else None)});
posts tagged `#remote` are read as remote/hybrid in {ok_rm} of {n_rm} ({pct(ok_rm / n_rm if n_rm else None)}).

**Caveats.** (1) The test set is posts that carry a direction hashtag: the channel's tagged posts are probably
easier than untagged ones and all of `@itmarket_uz` is unlabelled, so the true accuracy on all posts is likely lower.
(2) Hashtags are partly noisy labels (a post can be tagged `#frontend` and `#backend`; those are left out).
(3) The ~200 hand-labelled posts from the DESIGN_DOC are not done yet.
"""
    (OUT / "market-role-parser.md").write_text(text)
    experiments_json = {}
    for name, (v, t, predict) in out.items():
        per_role = f1_score(yte, predict([r[0] for r in test]), average=None, labels=range(len(parse.ROLES)),
                            zero_division=0)
        experiments_json[name] = {"val_2025": v, "test_2026": t,
                                  "test_f1_per_role": {r: float(per_role[i]) for i, r in enumerate(parse.ROLES)}}
    save_json("market-role-parser.json", {"sizes": sizes, "best_on_val": best, "test_support": dict(zip(parse.ROLES, map(int, support))),
                                          "experiments": experiments_json,
                                          "level_check": {"n": n_lv, "correct": ok_lv},
                                          "remote_check": {"n": n_rm, "correct": ok_rm}})


def write_forecast(result, yearly):
    t = result["table"]
    best = result["best"]
    lo, hi = result["interval"]
    rows = [(m, pp(t[m]["mae_2024"]), pp(t[m]["mae_2025"]), pp(t[m]["mae_valid"]),
             "-" if m == "naive" else pct(t[m]["dir_2026"]), pp(t[m]["mae_2026"]),
             f"{t[m]['n_2024']} / {t[m]['n_2025']} / {t[m]['n_2026']}") for m in MODELS]
    beat = t[best]["mae_valid"] < t["naive"]["mae_valid"]
    final = result["final"][best]
    # biggest misses of the chosen model on 2026
    misses = sorted(final, key=lambda r: -abs(r[2] - r[3]))[:10]
    miss_rows = [(f"{k[0]}:{k[1]}", pct(last), pct(a), pct(p)) for k, last, a, p in misses]
    roles_2026 = [(k[1], pct(last), pct(a), pct(p)) for k, last, a, p in sorted(final) if k[0] == "role"]
    fc = [f for f in result["forecast"]]
    role_fc = sorted([f for f in fc if f["kind"] == "role"], key=lambda f: -f["share"])
    skill_fc = sorted([f for f in fc if f["kind"] == "skill"], key=lambda f: -f["share"])[:25]
    fc_row = lambda f: (f["name"], pct(f["share_now"]), pct(f["share"]), f"{pct(f['low'])} - {pct(f['high'])}")
    text = f"""# Market radar: one-year demand forecast

Script: `offline/market/forecast.py`. Series: yearly share of vacancies that mention a role or a skill, 2019-2026
(~8 points). A series is forecast only if it has >= 20 vacancies in each of the three previous years
({result['n_series']} series exist: roles + skills with >= 5 vacancies). {NOTE_2026}

Models: naive (last year), linear (line through the last 3 years), gbm (ONE sklearn gradient boosting model for
all series: it learns the change of the share from the last 3 shares, the two last changes and the 3-year mean;
80 trees, depth 2, trained on all series and all earlier target years). GRU (model 4): **not built** (no torch in
the environment; the DESIGN_DOC marks it optional).

## Validation 2024-2025 (choose the model, build the interval)

Forecast 2024 from data up to 2023, forecast 2025 from data up to 2024; the model only sees the past.
MAE in percentage points (pp) of the share.

""" + table(["model", "MAE 2024", "MAE 2025", "MAE 2024-25", "direction 2026", "MAE 2026 (final check)",
             "series 2024 / 2025 / 2026"], rows) + f"""

Chosen by MAE on 2024-2025: **{best}**{'' if beat else ' (it did NOT beat the naive forecast; naive is the honest answer here)'}.
Direction = share of series where the sign of the change vs last year is right (series with a change below 0.05 pp skipped;
naive has no direction). 2026 columns were not looked at for the choice.

## 80 % interval

Errors (actual - forecast) of {best} on 2024 and 2025, all series together: 10th percentile {pp(lo)} pp, 90th percentile {pp(hi)} pp.
Interval = forecast + [{pp(lo)}, {pp(hi)}] pp, lower bound clipped at 0.

## Final check on 2026

Forecast 2026 from data up to 2025 with the chosen model, interval from 2024-2025 errors.

- MAE: {pp(t[best]['mae_2026'])} pp (naive {pp(t['naive']['mae_2026'])}, linear {pp(t['linear']['mae_2026'])}, gbm {pp(t['gbm']['mae_2026'])})
- direction accuracy: {pct(t[best]['dir_2026'])}
- coverage of the 80 % interval: {pct(result['coverage'])} of {len(final)} series

Roles, share of vacancies (last year / actual 2026 / forecast):

""" + table(["role", "2025", "2026 actual", "2026 forecast"], roles_2026) + """

Ten largest misses on 2026:

""" + table(["series", "2025", "2026 actual", "forecast"], miss_rows) + f"""

## Forecast 2027 ({best} trained on all years, interval as above)

Only a forecast if the trend continues; it is not a fact. Roles:

""" + table(["role", "2026", "2027 forecast", "80 % interval"], [fc_row(f) for f in role_fc]) + """

Top skills by forecast share:

""" + table(["skill", "2026", "2027 forecast", "80 % interval"], [fc_row(f) for f in skill_fc]) + """

## Caveats

- Few points per series (~8) and only 3 validation years of one kind of market: 2024-2025 differences between models can be noise.
- The interval is the same width (in pp) for every series, so it is too wide for rare skills and too narrow for the biggest ones.
- The source is two Telegram channels, mostly Tashkent; the channel mix changed over time (`@itmarket_uz` from 2021-10).
- Series shares of roles depend on the role parser (see `market-role-parser.md`).
"""
    (OUT / "market-forecast.md").write_text(text)
    top = lambda kind, n: [{k: f[k] for k in ("name", "share_now", "share", "low", "high")}
                           for f in sorted([f for f in fc if f["kind"] == kind], key=lambda f: -f["share"])[:n]]
    save_json("market-forecast.json", {
        "unit": "MAE in percentage points; shares are fractions",
        "models": {m: {"mae_pp_2024": 100 * t[m]["mae_2024"], "mae_pp_2025": 100 * t[m]["mae_2025"],
                       "mae_pp_valid": 100 * t[m]["mae_valid"], "mae_pp_2026": 100 * t[m]["mae_2026"],
                       "direction_accuracy_2026": None if m == "naive" else t[m]["dir_2026"],
                       "series": [t[m]["n_2024"], t[m]["n_2025"], t[m]["n_2026"]]} for m in MODELS},
        "gru": "not built",
        "chosen_model": best,
        "interval_pp": {"low": 100 * lo, "high": 100 * hi},
        "final_2026": {"mae_pp": 100 * t[best]["mae_2026"], "direction_accuracy": None if t[best]["dir_2026"] != t[best]["dir_2026"] else t[best]["dir_2026"],
                       "coverage_80": result["coverage"], "series": len(final)},
        "forecast_2027": {"roles": top("role", 10), "skills": top("skill", 25)}})


def print_summary(vacancies, yearly, result):
    def top(year, kind, key, n=10, reverse=True, min_demand=1):
        rows = [r for r in yearly if r["period"] == str(year) and r["kind"] == kind and r["demand"] >= min_demand
                and r[key] is not None]
        return sorted(rows, key=lambda r: r[key], reverse=reverse)[:n]
    for y in (2025, 2026):
        print(f"top-10 skills by share {y}:", [(r["name"], round(100 * r["share"], 1)) for r in top(y, "skill", "share")])
    print("fastest growing skills 2026 (demand >= 30):",
          [(r["name"], round(100 * r["growth"])) for r in top(2026, "skill", "growth", min_demand=30)])
    print("top gap-index skills 2026 (demand >= 30):",
          [(r["name"], round(r["gap_index"], 1)) for r in top(2026, "skill", "gap_index", min_demand=30)])
    for y in range(2019, 2027):
        roles = {r["name"]: round(100 * r["share"]) for r in yearly if r["period"] == str(y) and r["kind"] == "role"}
        print(y, roles)
    print("model table (MAE pp):", {m: (round(100 * v["mae_valid"], 2), round(100 * v["mae_2026"], 2))
                                    for m, v in result["table"].items()}, "best:", result["best"],
          "coverage 2026:", round(result["coverage"], 2))
    for f in sorted([f for f in result["forecast"] if f["kind"] == "role"], key=lambda f: -f["share"])[:6]:
        print("2027", f["name"], f"{100 * f['share']:.1f}% [{100 * f['low']:.1f}, {100 * f['high']:.1f}]")
