"""Experiments with the external data -> reports/experiments/market-external.md / .json (numbers only, no texts).
  A. seasonality of vacancy counts and their link to the temperature in Tashkent
  B. does adding yearly external features (macro, Stack Overflow, GitHub) help the gradient boosting forecast?
Run from run_pipeline.py or alone: python offline/market/external/experiments.py (needs the market tables in Postgres)."""
import collections
import csv
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.ensemble import GradientBoostingRegressor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import db
import forecast as fc

ROOT = HERE.parents[2]
OUT = ROOT / "reports" / "experiments"


# ---------- A. seasonality ----------
def monthly_counts():
    """Vacancies per month from the cleaned file (dates only). The first (July 2018) and the last month are partial."""
    counts = collections.Counter()
    for line in (ROOT / "data/market/clean/vacancies.jsonl").open():
        counts[json.loads(line)["date"][:7]] += 1
    months = sorted(counts)[1:-1]
    return {m: counts[m] for m in months}


def experiment_a(ext):
    counts = monthly_counts()
    months = list(counts)
    values = np.array([counts[m] for m in months], float)
    # detrend: divide by the centred 12-month rolling mean (2 x 12 window), lose 6 months at each end
    ratio = {}
    for i in range(6, len(months) - 6):
        trend = (values[i - 6] / 2 + values[i - 5:i + 6].sum() + values[i + 6] / 2) / 12
        ratio[months[i]] = values[i] / trend
    by_month = collections.defaultdict(list)
    for m, r in ratio.items():
        by_month[int(m[5:])].append(r)
    groups = [by_month[k] for k in range(1, 13)]
    kw, anova = stats.kruskal(*groups).pvalue, stats.f_oneway(*groups).pvalue
    temp = {p: v for s, name, p, v in ext if name == "temp_tashkent"}
    common = [m for m in ratio if m in temp]
    r = np.array([ratio[m] for m in common])
    t = np.array([temp[m] for m in common])
    pear, spear = stats.pearsonr(r, t), stats.spearmanr(r, t)
    # partial out the month of the year: correlate what is left after removing each month's own mean
    month_of = np.array([int(m[5:]) for m in common])
    r_res = r - np.array([np.mean(by_month[k]) for k in month_of])
    t_res = t - np.array([t[month_of == k].mean() for k in month_of])
    part = stats.pearsonr(r_res, t_res)
    res = {"months_used": len(common), "first": common[0], "last": common[-1],
           "month_means": {k: round(float(np.mean(by_month[k])), 3) for k in range(1, 13)},
           "kruskal_p": float(kw), "anova_p": float(anova),
           "corr_temp_pearson": [float(pear[0]), float(pear[1])], "corr_temp_spearman": [float(spear[0]), float(spear[1])],
           "partial_corr_temp_given_month": [float(part[0]), float(part[1])]}
    season = kw < 0.05 and anova < 0.05
    res["conclusion"] = (
        f"Seasonality: {'yes' if season else 'no clear seasonality'} (Kruskal-Wallis p={kw:.3f}, ANOVA p={anova:.3f}). "
        f"Temperature: correlation {pear[0]:+.2f} (p={pear[1]:.3f}); after removing the month of the year {part[0]:+.2f} "
        f"(p={part[1]:.3f}), so weather {'adds' if part[1] < 0.05 else 'does not add'} anything beyond the month.")
    return res


# ---------- B. forecast ablation ----------
def yearly_rows():
    out = db.psql("COPY (SELECT year, kind, name, share, demand FROM market_yearly WHERE year >= 2018) TO STDOUT WITH CSV")
    return [{"period": y, "kind": k, "name": n, "share": float(s), "demand": int(d)}
            for y, k, n, s, d in csv.reader(io.StringIO(out))]


def lg(a, b):
    return math.log(a / b) if a and b else None


def exog_functions(ext):
    """Each returns the feature list for (series key, target year) from data of years before the target, or None."""
    d = collections.defaultdict(dict)
    for _, name, period, value in ext:
        if period[:4].isdigit() and len(period) == 4:
            d[name][int(period)] = value
    macro_names = ["gdp_growth", "ict_exports", "internet_users", "usd_uzs"]

    def macro(key, t):
        a, b = t - 1, t - 2
        try:
            return [d["gdp_growth"][a], lg(d["ict_exports"][a], d["ict_exports"][b]),
                    d["internet_users"][a] - d["internet_users"][b], lg(d["usd_uzs"][a], d["usd_uzs"][b])]
        except (KeyError, TypeError):
            return None

    def external(prefix):
        def f(key, t):
            g = lg(d.get(f"{prefix}:{key[1]}", {}).get(t - 1), d.get(f"{prefix}:{key[1]}", {}).get(t - 2))
            return None if key[0] != "skill" or g is None else [g]
        return f
    return {"macro": (macro, 4), "so": (external("so_share"), 1), "github": (external("gh_users"), 1)}


def gbm_predict(series, year, extras):
    """Same model as forecast.fit_gbm; `extras` = list of (function, width), missing values become 0."""
    def feats(k, t):
        row = fc.features(series[k], t, k[0] == "role")
        for f, width in extras:
            row += f(k, t) or [0.0] * width
        return row
    X, y = [], []
    for k, s in series.items():
        for t in range(fc.FIRST + 3, year):
            if t in s and fc.eligible(s, t):
                X.append(feats(k, t))
                y.append(fc.share(s, t) - fc.share(s, t - 1))
    model = GradientBoostingRegressor(n_estimators=80, max_depth=2, learning_rate=0.05, subsample=0.8,
                                      min_samples_leaf=5, random_state=0).fit(np.array(X), np.array(y))
    keys = [k for k, s in series.items() if fc.eligible(s, year) and year in s]
    pred = model.predict(np.array([feats(k, year) for k in keys]))
    return {k: max(0.0, fc.share(series[k], year - 1) + float(p)) for k, p in zip(keys, pred)}


def experiment_b(yearly, ext):
    series = fc.build_series(yearly)
    exo = exog_functions(ext)
    variants = {"naive": None, "gbm": [], "gbm+macro": [exo["macro"]], "gbm+SO": [exo["so"]],
                "gbm+GitHub": [exo["github"]], "gbm+all": list(exo.values())}
    preds = {}
    for name, extras in variants.items():
        for year in (2024, 2025, 2026):
            if extras is None:
                preds[name, year] = {k: fc.share(series[k], year - 1) for k in series
                                     if fc.eligible(series[k], year) and year in series[k]}
            else:
                preds[name, year] = gbm_predict(series, year, extras)

    def mae(name, years, keys=None):
        errs = [abs(fc.share(series[k], y) - p) for y in years for k, p in preds[name, y].items() if keys is None or k in keys]
        return 100 * float(np.mean(errs)) if errs else float("nan")

    table = {n: {"mae_2024": mae(n, [2024]), "mae_2025": mae(n, [2025]), "mae_valid": mae(n, [2024, 2025]),
                 "mae_2026": mae(n, [2026])} for n in variants}
    # coverage: eligible series (target 2025) that have each feature
    keys25 = list(preds["naive", 2025])
    cover = {"macro": len(keys25), "so": sum(1 for k in keys25 if exo["so"][0](k, 2025)),
             "github": sum(1 for k in keys25 if exo["github"][0](k, 2025)), "series_2025": len(keys25)}
    # on the covered series only, vs naive and plain gbm (valid years pooled)
    subsets = {}
    for label, f, name in [("SO", exo["so"][0], "gbm+SO"), ("GitHub", exo["github"][0], "gbm+GitHub")]:
        keys = {k for k in keys25 if f(k, 2025)}
        subsets[label] = {"n": len(keys), "naive": mae("naive", [2024, 2025], keys), "gbm": mae("gbm", [2024, 2025], keys),
                          "variant": mae(name, [2024, 2025], keys)}
    # keep naive unless a variant beats it in BOTH validation years by >= 0.1 pp
    wins = [n for n in variants if n != "naive" and table[n]["mae_2024"] < table["naive"]["mae_2024"] - 0.1
            and table[n]["mae_2025"] < table["naive"]["mae_2025"] - 0.1]
    best_gbm = min((n for n in variants if n != "naive"), key=lambda n: table[n]["mae_valid"])
    return {"table": table, "coverage": cover, "covered_subsets": subsets, "choice": wins[0] if wins else "naive",
            "best_gbm_variant_on_valid": best_gbm}


# ---------- report ----------
def run(yearly, ext):
    a, b = experiment_a(ext), experiment_b(yearly, ext)
    (OUT / "market-external.json").write_text(json.dumps({"A_seasonality": a, "B_ablation": b}, indent=1))
    t = b["table"]
    rows = "\n".join(f"| {n} | {v['mae_2024']:.2f} | {v['mae_2025']:.2f} | {v['mae_valid']:.2f} | {v['mae_2026']:.2f} |"
                     for n, v in t.items())
    sub = "\n".join(f"| {k} | {v['n']} | {v['naive']:.2f} | {v['gbm']:.2f} | {v['variant']:.2f} |"
                    for k, v in b["covered_subsets"].items())
    month_row = " | ".join(f"{a['month_means'][k]:.2f}" for k in range(1, 13))
    c = b["coverage"]
    md = f"""# Market radar: external data sources

Code: `offline/market/external/` (collectors, `experiments.py`). Raw responses are cached in `data/market/external/`.

## A. Seasonality and weather

Monthly vacancy counts (complete months), divided by the centred 12-month rolling mean; {a['months_used']} months, {a['first']} .. {a['last']}.

| month | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mean ratio | {month_row} |

- Kruskal-Wallis p = {a['kruskal_p']:.3f}, one-way ANOVA p = {a['anova_p']:.3f}
- correlation with mean monthly temperature in Tashkent: Pearson {a['corr_temp_pearson'][0]:+.2f} (p = {a['corr_temp_pearson'][1]:.3f}), Spearman {a['corr_temp_spearman'][0]:+.2f} (p = {a['corr_temp_spearman'][1]:.3f})
- partial (month-of-year mean removed from both): {a['partial_corr_temp_given_month'][0]:+.2f} (p = {a['partial_corr_temp_given_month'][1]:.3f})

**{a['conclusion']}**

## B. Forecast ablation (gradient boosting with external yearly features)

Same folds as `market-forecast.md`: choose on 2024 and 2025, 2026 is the final check and was not used for the choice.
MAE in percentage points of the share. Features for target year t use only years before t: macro = GDP growth, ICT service
exports growth, internet users change, USD/UZS growth (same value for all series); SO = log growth of the Stack Overflow tag share
(skills only); GitHub = log growth of cumulative Uzbekistan GitHub users of the language (language skills only). Missing -> 0.

| model | MAE 2024 | MAE 2025 | MAE 2024-25 | MAE 2026 (check) |
|---|---|---|---|---|
{rows}

Coverage (eligible series in 2025: {c['series_2025']}): macro {c['macro']}, Stack Overflow {c['so']}, GitHub {c['github']}.
On the covered series only (MAE 2024-25):

| feature | series | naive | gbm | gbm + feature |
|---|---|---|---|---|
{sub}

**Choice: {b['choice']}** (a variant must beat naive by >= 0.1 pp in both 2024 and 2025). Best gradient boosting variant on 2024-25: {b['best_gbm_variant_on_valid']}.
Caveat: macro values are one number per year for all series, so with 2-3 training years the model can hardly learn from them.
"""
    (OUT / "market-external.md").write_text(md)
    return a, b


if __name__ == "__main__":
    import collect_all
    ext = collect_all.collect()[0]
    a, b = run(yearly_rows(), ext)
    print(a["conclusion"])
    print(json.dumps(b["table"], indent=1), b["coverage"], b["choice"])
