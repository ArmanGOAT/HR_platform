"""One search: query understanding -> ranker -> filters -> dedup by person -> top-k with explanations."""
from hr_core.skills import extract_skills
from hr_core.tokenize import token_spans, tokenize

from .index import Index
from .rankers import Query

SNIPPET_LEN = 300
RARE_SHARE = 0.2  # a query word is worth highlighting if fewer than 20 % of chunks contain it


def understand(text: str, skill_index) -> Query:
    return Query(text=text, tokens=tokenize(text), skills=extract_skills(text, skill_index))


def apply_filters(scores: dict[str, float], index: Index, filters: dict | None) -> dict[str, float]:
    min_years = (filters or {}).get("min_experience_years")
    if min_years is None:
        return scores
    # unknown experience passes: ingest does not extract it yet, a strict filter would return nothing
    def passes(rid: str) -> bool:
        years = index.resumes[rid].experience_years
        return years is None or years >= min_years
    return {rid: s for rid, s in scores.items() if passes(rid)}


def dedup_by_person(ranked: list[tuple[str, float]], index: Index) -> list[tuple[str, float]]:
    """ranked is sorted best first; keep the first resume of every person_key."""
    seen, result = set(), []
    for rid, score in ranked:
        key = index.resumes[rid].person_key
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        result.append((rid, score))
    return result


def skill_match(query_skills: list[str], resume_skills: list[str]) -> tuple[list[str], list[str]]:
    have = {s.lower() for s in resume_skills}
    matched = [s for s in query_skills if s.lower() in have]
    missing = [s for s in query_skills if s.lower() not in have]
    return matched, missing


def highlight_terms(query: Query, index: Index) -> set[str]:
    """Words to mark in snippets: rare query words and the words of the query skills."""
    terms = {t for t in query.tokens if index.bm25.df(t) < RARE_SHARE * max(index.bm25.n, 1)}
    for skill in query.skills:
        terms.update(tokenize(skill))
    return terms


def make_highlight(resume, terms: set[str]) -> dict | None:
    """The chunk with the most distinct matched words, cut to a short snippet with [start, end) spans."""
    best, best_hits = None, 0
    for chunk in resume.chunks:
        hits = len(terms & set(chunk.tokens))
        if hits > best_hits:
            best, best_hits = chunk, hits
    if best is None:
        return None
    text = " ".join(best.text.split())  # collapse whitespace first so spans stay valid
    spans = [(s, e) for s, e, t in token_spans(text) if t in terms]
    start = max(0, spans[0][0] - 80)
    start = text.rfind(" ", 0, start) + 1 if start else 0  # do not start in the middle of a word
    snippet = text[start:start + SNIPPET_LEN]
    spans = [[s - start, e - start] for s, e in spans if s >= start and e <= start + SNIPPET_LEN]
    return {"chunk_id": best.id, "section": best.section, "text": snippet, "spans": spans}


def run_search(query: Query, ranker, index: Index, top_k: int, filters: dict | None) -> dict:
    scores = apply_filters(ranker.score(query, index), index, filters)
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))  # ties: by id, so results are stable
    ranked = dedup_by_person(ranked, index)
    terms = highlight_terms(query, index)
    results = []
    for rank, (rid, score) in enumerate(ranked[:top_k], start=1):
        resume = index.resumes[rid]
        matched, missing = skill_match(query.skills, resume.skills)
        highlight = make_highlight(resume, terms)
        results.append({
            "rank": rank, "resume_id": rid, "score": round(score, 4), "title": resume.title,
            "skills": resume.skills, "experience_years": resume.experience_years,
            "matched_terms": matched, "missing_terms": missing,
            "highlights": [highlight] if highlight else [], "evidence": None,
        })
    return {"total_candidates": len(ranked), "results": results}
