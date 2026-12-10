# Market radar: external data sources

Code: `offline/market/external/` (collectors, `experiments.py`). Raw responses are cached in `data/market/external/`.

## A. Seasonality and weather

Monthly vacancy counts (complete months), divided by the centred 12-month rolling mean; 88 months, 2019-02 .. 2026-05.

| month | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mean ratio | 1.08 | 1.08 | 1.00 | 0.94 | 0.86 | 0.97 | 1.01 | 1.10 | 0.98 | 0.99 | 1.11 | 0.81 |

- Kruskal-Wallis p = 0.055, one-way ANOVA p = 0.025
- correlation with mean monthly temperature in Tashkent: Pearson -0.02 (p = 0.837), Spearman -0.04 (p = 0.692)
- partial (month-of-year mean removed from both): +0.05 (p = 0.640)

**Seasonality: no clear seasonality (Kruskal-Wallis p=0.055, ANOVA p=0.025). Temperature: correlation -0.02 (p=0.837); after removing the month of the year +0.05 (p=0.640), so weather does not add anything beyond the month.**

## B. Forecast ablation (gradient boosting with external yearly features)

Same folds as `market-forecast.md`: choose on 2024 and 2025, 2026 is the final check and was not used for the choice.
MAE in percentage points of the share. Features for target year t use only years before t: macro = GDP growth, ICT service
exports growth, internet users change, USD/UZS growth (same value for all series); SO = log growth of the Stack Overflow tag share
(skills only); GitHub = log growth of cumulative Uzbekistan GitHub users of the language (language skills only). Missing -> 0.

| model | MAE 2024 | MAE 2025 | MAE 2024-25 | MAE 2026 (check) |
|---|---|---|---|---|
| naive | 2.20 | 2.05 | 2.13 | 2.57 |
| gbm | 2.89 | 2.29 | 2.60 | 2.81 |
| gbm+macro | 2.85 | 2.00 | 2.43 | 2.67 |
| gbm+SO | 2.96 | 2.29 | 2.63 | 2.74 |
| gbm+GitHub | 2.89 | 2.29 | 2.59 | 2.82 |
| gbm+all | 2.88 | 1.97 | 2.43 | 2.62 |

Coverage (eligible series in 2025: 43): macro 43, Stack Overflow 22, GitHub 5.
On the covered series only (MAE 2024-25):

| feature | series | naive | gbm | gbm + feature |
|---|---|---|---|---|
| SO | 22 | 2.11 | 2.77 | 2.79 |
| GitHub | 5 | 1.95 | 2.59 | 2.58 |

**Choice: naive** (a variant must beat naive by >= 0.1 pp in both 2024 and 2025). Best gradient boosting variant on 2024-25: gbm+macro.
Caveat: macro values are one number per year for all series, so with 2-3 training years the model can hardly learn from them.
