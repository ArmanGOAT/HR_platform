"""Step 3: demand, supply and gap index per year and per quarter, plus similar skills.

Input: parsed vacancies (list of dicts with year, quarter, role, level, work_format, skills)
and ready resumes (date + skills, one per person). Plain dicts and counters, no pandas.

Definitions (DESIGN_DOC part III, ARCHITECTURE 9.5):
  share      = vacancies that mention the skill / role  /  all vacancies of the period
  supply     = resumes with the skill (one per person), supply_share = that / all resumes of the period
  gap_index  = share / supply_share   (> 1: fewer candidates than the market asks for)
  growth     = share / share of the same period a year earlier - 1
"""
from __future__ import annotations

import collections
import math

MIN_TOTAL = 5            # skills with fewer vacancies in all years together are not stored at all
MIN_SUPPLY_FOR_GAP = 3   # fewer resumes with the skill: the share is noise, gap index stays empty
MIN_PREV_FOR_GROWTH = 6  # fewer vacancies a year earlier: growth stays empty


def quarter_of(date: str) -> str:
    return f"{date[:4]}-Q{(int(date[5:7]) - 1) // 3 + 1}"


def previous_year(period: str) -> str:
    return f"{int(period[:4]) - 1}{period[4:]}"


def count_items(vacancies, period_of):
    """{period: Counter with 'total', ('skill', name), ('role', name)}"""
    counts = collections.defaultdict(collections.Counter)
    for v in vacancies:
        c = counts[period_of(v)]
        c["total"] += 1
        c[("role", v["role"])] += 1
        for s in v["skills"]:
            c[("skill", s)] += 1
    return counts


def count_resumes(resumes, period_of):
    counts = collections.defaultdict(collections.Counter)
    for r in resumes:
        c = counts[period_of(r)]
        c["total"] += 1
        for s in set(r["skills"]):
            c[("skill", s)] += 1
    return counts


def build_table(vac_counts, res_counts, min_year):
    """One row per (period, kind, name)."""
    overall = collections.Counter()
    for c in vac_counts.values():
        for key, n in c.items():
            if key != "total":
                overall[key] += n
    names = [k for k, n in overall.items() if k[0] == "role" or n >= MIN_TOTAL]
    rows = []
    for period in sorted(vac_counts):
        if int(period[:4]) < min_year:
            continue
        total = vac_counts[period]["total"]
        res_total = res_counts[period]["total"] if period in res_counts else 0
        prev = vac_counts.get(previous_year(period))
        for kind, name in names:
            demand = vac_counts[period][(kind, name)]
            share = demand / total
            growth = None
            if prev and prev[(kind, name)] >= MIN_PREV_FOR_GROWTH:
                growth = share / (prev[(kind, name)] / prev["total"]) - 1
            supply = supply_share = gap = None
            if kind == "skill" and res_total:
                supply = res_counts[period][(kind, name)]
                supply_share = supply / res_total
                if supply >= MIN_SUPPLY_FOR_GAP:
                    gap = share / supply_share
            rows.append({"period": period, "kind": kind, "name": name, "demand": demand, "total": total,
                         "share": share, "growth": growth, "supply": supply, "supply_share": supply_share,
                         "gap_index": gap})
    return rows


def skill_neighbors(vacancies, year, top=10, min_count=15):
    """Similar skills = skills that appear in similar vacancies (cosine of PPMI co-occurrence rows).
    A cheap stand-in for skill2vec; it is the count-based baseline the DESIGN_DOC compares with."""
    docs = [v["skills"] for v in vacancies if v["year"] == year and len(v["skills"]) > 1]
    freq = collections.Counter(s for d in docs for s in set(d))
    skills = [s for s, n in freq.items() if n >= min_count]
    keep = set(skills)
    pair = collections.Counter()
    for d in docs:
        d = [s for s in set(d) if s in keep]
        for a in d:
            for b in d:
                if a != b:
                    pair[(a, b)] += 1
    n_docs = len(docs)
    vec = {s: {} for s in skills}
    for (a, b), n in pair.items():
        pmi = math.log(n * n_docs / (freq[a] * freq[b]))
        if pmi > 0:
            vec[a][b] = pmi
    norm = {s: math.sqrt(sum(x * x for x in v.values())) for s, v in vec.items()}
    out = []
    for a in skills:
        sims = []
        for b in skills:
            if a != b and norm[a] and norm[b]:
                dot = sum(x * vec[b].get(k, 0) for k, x in vec[a].items())
                sims.append((dot / (norm[a] * norm[b]), b))
        for sim, b in sorted(sims, reverse=True)[:top]:
            out.append({"skill": a, "neighbor": b, "similarity": sim, "year": year})
    return out
