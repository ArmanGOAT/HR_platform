# Notebooks

Aggregate numbers and charts only (no resume or vacancy texts). They read saved results and retrain nothing.

- `01_data_overview.ipynb` - resumes by status and language (gateway `/api/stats`), vacancies after each cleaning step and per year (`reports/experiments/market-cleaning.json`).
- `02_market_radar.ipynb` - role parser and forecast tables and charts (`market-role-parser.json`, `market-forecast.json`), top skills and role shares by year (gateway `/api/market/*`).

Run: `pip install pandas matplotlib requests jupyter`, then `jupyter notebook notebooks/`.
The gateway (`docker compose up`) is needed only for the resume and API charts; without it those cells print a note.
