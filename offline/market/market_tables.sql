-- Market radar tables (docs/ARCHITECTURE.md 9.5). Same text as the end of infra/postgres/init.sql;
-- offline/market/run_pipeline.py runs it before loading, so an existing database gets the tables too.

-- one row per clean vacancy post; no post text and no contacts are stored
CREATE TABLE IF NOT EXISTS vacancies (
    id          TEXT PRIMARY KEY,                -- "<channel>:<post id>"
    channel     TEXT NOT NULL,
    posted_at   DATE NOT NULL,
    year        SMALLINT NOT NULL,
    quarter     TEXT NOT NULL,                   -- 2026-Q4
    language    TEXT,                            -- en / ru / uz / unknown
    role        TEXT NOT NULL,                   -- Backend, Frontend, Fullstack, Mobile, Data/ML, DevOps, QA, Design, PM/BA, Other
    role_source TEXT NOT NULL,                   -- hashtag (the channel's own tag) or model
    level       TEXT,                            -- intern / junior / middle / senior / lead, NULL if not named
    work_format TEXT,                            -- remote / office / hybrid, NULL if not named
    skills      TEXT[] NOT NULL DEFAULT '{}'
);

-- demand share, supply and gap index per quarter, for skills and roles
CREATE TABLE IF NOT EXISTS market_quarterly (
    quarter      TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('skill', 'role')),
    name         TEXT NOT NULL,
    demand       INTEGER NOT NULL,               -- vacancies with the skill / role in the quarter
    total        INTEGER NOT NULL,               -- all vacancies of the quarter
    share        REAL NOT NULL,                  -- demand / total
    growth       REAL,                           -- share vs the same quarter a year ago, NULL if too few then
    supply       INTEGER,                        -- resumes with the skill (skills only)
    supply_share REAL,
    gap_index    REAL,                           -- share / supply_share, NULL if fewer than 3 resumes
    PRIMARY KEY (quarter, kind, name)
);

-- the same per calendar year (2018 and the current year are incomplete: compare shares, not counts)
CREATE TABLE IF NOT EXISTS market_yearly (
    year         SMALLINT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('skill', 'role')),
    name         TEXT NOT NULL,
    demand       INTEGER NOT NULL,
    total        INTEGER NOT NULL,
    share        REAL NOT NULL,
    growth       REAL,
    supply       INTEGER,
    supply_share REAL,
    gap_index    REAL,
    PRIMARY KEY (year, kind, name)
);

-- forecast of the next year's share with an 80 % interval (only series with >= 20 vacancies in each of the last 3 years)
CREATE TABLE IF NOT EXISTS market_forecast (
    kind         TEXT NOT NULL CHECK (kind IN ('skill', 'role')),
    name         TEXT NOT NULL,
    year         SMALLINT NOT NULL,
    share        REAL NOT NULL,
    low          REAL NOT NULL,
    high         REAL NOT NULL,
    share_now    REAL NOT NULL,                  -- the share of the last full year
    model        TEXT NOT NULL,                  -- the model chosen on 2024-2025
    version      TEXT NOT NULL,
    backtest_mae REAL NOT NULL,                  -- final check on 2026, as a share (0.012 = 1.2 pp)
    PRIMARY KEY (kind, name, year)
);

-- similar skills: skills that appear in similar vacancies (co-occurrence PPMI + cosine, latest full year)
CREATE TABLE IF NOT EXISTS skill_neighbors (
    skill      TEXT NOT NULL,
    neighbor   TEXT NOT NULL,
    similarity REAL NOT NULL,
    year       SMALLINT NOT NULL,
    PRIMARY KEY (skill, neighbor, year)
);

-- run information for the overview page: sizes, dates, parser and forecast versions
CREATE TABLE IF NOT EXISTS market_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- external open data (weather, World Bank, CBU, Stack Overflow, GitHub, hh.uz): numbers only
CREATE TABLE IF NOT EXISTS market_external (
    source TEXT NOT NULL,
    series TEXT NOT NULL,
    period TEXT NOT NULL,
    value  DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (source, series, period)
);

CREATE INDEX IF NOT EXISTS vacancies_year_idx ON vacancies (year);
CREATE INDEX IF NOT EXISTS vacancies_quarter_idx ON vacancies (quarter);
CREATE INDEX IF NOT EXISTS market_quarterly_kind_idx ON market_quarterly (kind, name);
