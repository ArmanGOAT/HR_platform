# Market radar: one-year demand forecast

Script: `offline/market/forecast.py`. Series: yearly share of vacancies that mention a role or a skill, 2019-2026
(~8 points). A series is forecast only if it has >= 20 vacancies in each of the three previous years
(165 series exist: roles + skills with >= 5 vacancies). 2026 runs to early December (the last post is from December), so its share is almost a full year.

Models: naive (last year), linear (line through the last 3 years), gbm (ONE sklearn gradient boosting model for
all series: it learns the change of the share from the last 3 shares, the two last changes and the 3-year mean;
80 trees, depth 2, trained on all series and all earlier target years). GRU (model 4): **not built** (no torch in
the environment; the DESIGN_DOC marks it optional).

## Validation 2024-2025 (choose the model, build the interval)

Forecast 2024 from data up to 2023, forecast 2025 from data up to 2024; the model only sees the past.
MAE in percentage points (pp) of the share.

| model | MAE 2024 | MAE 2025 | MAE 2024-25 | direction 2026 | MAE 2026 (final check) | series 2024 / 2025 / 2026 |
|---|---|---|---|---|---|---|
| naive | 2.20 | 2.05 | 2.13 | - | 2.57 | 45 / 43 / 41 |
| linear | 3.66 | 2.49 | 3.09 | 29.3% | 3.71 | 45 / 43 / 41 |
| gbm | 2.89 | 2.29 | 2.60 | 46.3% | 2.81 | 45 / 43 / 41 |

Chosen by MAE on 2024-2025: **naive** (it did NOT beat the naive forecast; naive is the honest answer here).
Direction = share of series where the sign of the change vs last year is right (series with a change below 0.05 pp skipped;
naive has no direction). 2026 columns were not looked at for the choice.

## 80 % interval

Errors (actual - forecast) of naive on 2024 and 2025, all series together: 10th percentile -1.62 pp, 90th percentile 4.95 pp.
Interval = forecast + [-1.62, 4.95] pp, lower bound clipped at 0.

## Final check on 2026

Forecast 2026 from data up to 2025 with the chosen model, interval from 2024-2025 errors.

- MAE: 2.57 pp (naive 2.57, linear 3.71, gbm 2.81)
- direction accuracy: -
- coverage of the 80 % interval: 48.8% of 41 series

Roles, share of vacancies (last year / actual 2026 / forecast):

| role | 2025 | 2026 actual | 2026 forecast |
|---|---|---|---|
| Backend | 25.5% | 19.5% | 25.5% |
| Design | 7.0% | 5.8% | 7.0% |
| DevOps | 4.8% | 7.1% | 4.8% |
| Frontend | 9.5% | 9.1% | 9.5% |
| Fullstack | 5.3% | 4.1% | 5.3% |
| Mobile | 8.2% | 5.8% | 8.2% |
| Other | 19.6% | 26.3% | 19.6% |
| PM/BA | 9.7% | 4.8% | 9.7% |
| QA | 6.1% | 5.3% | 6.1% |

Ten largest misses on 2026:

| series | 2025 | 2026 actual | forecast |
|---|---|---|---|
| skill:Python | 13.3% | 21.3% | 13.3% |
| role:Other | 19.6% | 26.3% | 19.6% |
| role:Backend | 25.5% | 19.5% | 25.5% |
| skill:Agile | 10.0% | 4.3% | 10.0% |
| skill:UI/UX Design | 13.1% | 7.8% | 13.1% |
| skill:PostgreSQL | 22.1% | 17.2% | 22.1% |
| role:PM/BA | 9.7% | 4.8% | 9.7% |
| skill:REST API | 29.3% | 24.6% | 29.3% |
| skill:SQL | 17.2% | 21.8% | 17.2% |
| skill:PHP | 8.5% | 4.8% | 8.5% |

## Forecast 2027 (naive trained on all years, interval as above)

Only a forecast if the trend continues; it is not a fact. Roles:

| role | 2026 | 2027 forecast | 80 % interval |
|---|---|---|---|
| Other | 26.3% | 26.3% | 24.7% - 31.3% |
| Backend | 19.5% | 19.5% | 17.9% - 24.4% |
| Frontend | 9.1% | 9.1% | 7.5% - 14.1% |
| DevOps | 7.1% | 7.1% | 5.5% - 12.0% |
| Design | 5.8% | 5.8% | 4.2% - 10.8% |
| Mobile | 5.8% | 5.8% | 4.2% - 10.8% |
| QA | 5.3% | 5.3% | 3.7% - 10.3% |

Top skills by forecast share:

| skill | 2026 | 2027 forecast | 80 % interval |
|---|---|---|---|
| REST API | 24.6% | 24.6% | 22.9% - 29.5% |
| SQL | 21.8% | 21.8% | 20.2% - 26.7% |
| Python | 21.3% | 21.3% | 19.6% - 26.2% |
| Git | 20.8% | 20.8% | 19.1% - 25.7% |
| Docker | 19.0% | 19.0% | 17.4% - 23.9% |
| PostgreSQL | 17.2% | 17.2% | 15.6% - 22.2% |
| JavaScript | 14.2% | 14.2% | 12.6% - 19.1% |
| CI/CD | 14.2% | 14.2% | 12.6% - 19.1% |
| React | 11.1% | 11.1% | 9.5% - 16.1% |
| HTML | 10.4% | 10.4% | 8.8% - 15.3% |
| CSS | 10.4% | 10.4% | 8.8% - 15.3% |
| TypeScript | 10.4% | 10.4% | 8.8% - 15.3% |
| GitHub | 8.6% | 8.6% | 7.0% - 13.6% |
| Redis | 8.1% | 8.1% | 6.5% - 13.1% |
| Linux | 8.1% | 8.1% | 6.5% - 13.1% |
| UI/UX Design | 7.8% | 7.8% | 6.2% - 12.8% |
| Jira | 7.3% | 7.3% | 5.7% - 12.3% |
| MySQL | 6.6% | 6.6% | 5.0% - 11.5% |
| Node.js | 6.3% | 6.3% | 4.7% - 11.3% |
| Figma | 6.3% | 6.3% | 4.7% - 11.3% |
| AWS | 6.1% | 6.1% | 4.5% - 11.0% |
| Kubernetes | 5.3% | 5.3% | 3.7% - 10.3% |
| Vue.js | 5.3% | 5.3% | 3.7% - 10.3% |

## Caveats

- Few points per series (~8) and only 3 validation years of one kind of market: 2024-2025 differences between models can be noise.
- The interval is the same width (in pp) for every series, so it is too wide for rare skills and too narrow for the biggest ones.
- The source is two Telegram channels, mostly Tashkent; the channel mix changed over time (`@itmarket_uz` from 2021-10).
- Series shares of roles depend on the role parser (see `market-role-parser.md`).
