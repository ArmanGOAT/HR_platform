"""Step 4: one-year-ahead forecast of the yearly demand share of every role and frequent skill.

Series = share of vacancies per year, 2019..2026 (about 8 points each).
Models (DESIGN_DOC part III, 27):
  1 naive   next year = this year
  2 linear  straight line through the last 3 years
  3 gbm     ONE gradient boosting model for all series, learns the change from lags
  4 GRU     not built (no torch, see report)
Check as in section 28: forecast 2024 from data up to 2023 and 2025 from data up to 2024 -> pick the model
by MAE and build the 80 % interval from these errors; 2026 is the final check; then forecast 2027.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor

FIRST = 2019
MIN_VACANCIES = 20                 # in each of the last three years
VALID_YEARS = (2024, 2025)         # choose the model, build the interval
FINAL_YEAR = 2026                  # final check, not used for choosing
MODELS = ["naive", "linear", "gbm"]


def build_series(yearly_rows):
    """{(kind, name): {year: (share, demand)}} from the aggregate rows (one row per year)."""
    series = {}
    for r in yearly_rows:
        series.setdefault((r["kind"], r["name"]), {})[int(r["period"])] = (r["share"], r["demand"])
    return series


def eligible(s, year):
    """Series that have >= MIN_VACANCIES in each of the three years before `year`."""
    return all(y in s and s[y][1] >= MIN_VACANCIES for y in (year - 3, year - 2, year - 1)) and year - 3 >= FIRST


def share(s, y):
    return s[y][0]


def features(s, year, is_role):
    a, b, c = share(s, year - 1), share(s, year - 2), share(s, year - 3)
    return [a, a - b, b - c, (a + b + c) / 3, float(is_role)]


def fit_gbm(series, last_year):
    """Train on every (series, target year <= last_year) pair: this is where the ~100 series add up
    to a few hundred examples."""
    X, y = [], []
    for (kind, _), s in series.items():
        for t in range(FIRST + 3, last_year + 1):
            if t in s and eligible(s, t):
                X.append(features(s, t, kind == "role"))
                y.append(share(s, t) - share(s, t - 1))          # learn the change, not the level
    model = GradientBoostingRegressor(n_estimators=80, max_depth=2, learning_rate=0.05, subsample=0.8,
                                      min_samples_leaf=5, random_state=0)
    return model.fit(np.array(X), np.array(y)), len(y)


def predict_all(series, year, models=MODELS):
    """Forecast `year` for every eligible series, using only data before `year`.
    Returns {model: {key: predicted share}}."""
    keys = [k for k, s in series.items() if eligible(s, year)]
    out = {m: {} for m in models}
    gbm = fit_gbm(series, year - 1)[0] if "gbm" in models else None
    for k in keys:
        s = series[k]
        last = share(s, year - 1)
        out["naive"][k] = last
        if "linear" in models:
            slope = np.polyfit([year - 3, year - 2, year - 1], [share(s, y) for y in (year - 3, year - 2, year - 1)], 1)
            out["linear"][k] = max(0.0, float(np.polyval(slope, year)))
        if gbm is not None:
            out["gbm"][k] = max(0.0, last + float(gbm.predict(np.array([features(s, year, k[0] == "role")]))[0]))
    return out


def backtest(series, year):
    """Per model: list of (key, last year's share, actual, predicted) for one test year."""
    preds = predict_all(series, year)
    return {m: [(k, share(series[k], year - 1), share(series[k], year), p) for k, p in d.items() if year in series[k]]
            for m, d in preds.items()}


def mae(rows):
    return float(np.mean([abs(a - p) for _, _, a, p in rows]))


def direction_accuracy(rows, tol=0.0005):
    """Share of series where the forecast gets the sign of the change right. Series whose actual change is
    below 0.05 percentage points are skipped (no real direction). The naive forecast has no direction."""
    ok = n = 0
    for _, last, a, p in rows:
        if abs(a - last) < tol:
            continue
        n += 1
        ok += (p - last) * (a - last) > 0
    return ok / n if n else float("nan")


def run(yearly_rows):
    """Everything: backtests, model choice, interval, final check, forecast of the next year."""
    series = build_series(yearly_rows)
    valid = {y: backtest(series, y) for y in VALID_YEARS}
    final = backtest(series, FINAL_YEAR)

    table = {}
    for m in MODELS:
        pooled = valid[2024][m] + valid[2025][m]
        table[m] = {"mae_2024": mae(valid[2024][m]), "mae_2025": mae(valid[2025][m]), "mae_valid": mae(pooled),
                    "mae_2026": mae(final[m]), "dir_2026": float("nan") if m == "naive" else direction_accuracy(final[m]),
                    "n_2024": len(valid[2024][m]), "n_2025": len(valid[2025][m]), "n_2026": len(final[m])}
    best = min(MODELS, key=lambda m: table[m]["mae_valid"])

    errors = [a - p for _, _, a, p in valid[2024][best] + valid[2025][best]]
    lo_err, hi_err = np.percentile(errors, [10, 90])

    hits = [(p + lo_err) <= a <= (p + hi_err) for _, _, a, p in final[best]]
    coverage = float(np.mean(hits))
    # the same coverage for the other models, to show how interval width follows the model error
    next_year = FINAL_YEAR + 1
    next_pred = predict_all(series, next_year)[best]
    forecast = []
    for k, p in next_pred.items():
        forecast.append({"kind": k[0], "name": k[1], "year": next_year, "share": p,
                         "low": max(0.0, p + lo_err), "high": max(0.0, p + hi_err),
                         "share_now": share(series[k], FINAL_YEAR), "model": best,
                         "backtest_mae": table[best]["mae_2026"]})
    return {"table": table, "best": best, "interval": (float(lo_err), float(hi_err)), "coverage": coverage,
            "valid": valid, "final": final, "forecast": forecast, "n_series": len(series)}
