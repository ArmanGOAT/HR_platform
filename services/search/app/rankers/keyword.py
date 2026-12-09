from . import Ranker


class KeywordRanker(Ranker):
    id = "keyword"
    name = "Keyword match (baseline)"
    version = "0.1.0"
    description = "Counts the skills of the vacancy that the resume also lists."

    def score(self, query, index):
        wanted = {s.lower() for s in query.skills}
        scores = {}
        for rid, resume in index.resumes.items():
            hits = len(wanted & {s.lower() for s in resume.skills})
            if hits:
                scores[rid] = float(hits)
        return scores
