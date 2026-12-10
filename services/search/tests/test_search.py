"""Unit tests without Postgres. Run from services/search:  python -m unittest discover -s tests -t ."""
import math
import unittest

from hr_core.skills import build_index
from hr_core.tokenize import tokenize

from app.bm25 import BM25
from app.index import Chunk, Index, Resume
from app.rankers import RANKERS
from app.rankers.encoder import mix
from app.rankers.ltr import FEATURES, LtrRanker, candidate_features
from app.search import run_search, skill_match, understand

SKILLS = build_index({"Python": [], "Django": [], "C++": [], "Docker": [], "PostgreSQL": ["Postgres"]})


class TokenizerTest(unittest.TestCase):
    def test_special_tokens_kept(self):
        self.assertEqual(tokenize("C++, C# and .NET with Node.js"), ["c++", "c#", ".net", "node.js"])

    def test_tags_dropped(self):
        self.assertEqual(tokenize("[NAME 1] wrote Python, [EMAIL] [PHONE]"), ["wrote", "python"])

    def test_stopwords_and_case(self):
        self.assertEqual(tokenize("The Python and the Django."), ["python", "django"])


class Bm25Test(unittest.TestCase):
    def setUp(self):
        # N=3, all lengths 2 (avg 2); "cat" in docs 0 and 2, "dog" in doc 1
        self.bm = BM25([["cat", "cat"], ["dog", "x"], ["cat", "y"]])

    def test_idf(self):
        self.assertAlmostEqual(self.bm.idf("dog"), math.log(1 + (3 - 1 + 0.5) / (1 + 0.5)))
        self.assertAlmostEqual(self.bm.idf("cat"), math.log(1 + (3 - 2 + 0.5) / (2 + 0.5)))

    def test_score_by_hand(self):
        # doc 0: tf=2, len=2, avg=2 -> norm=1; score = idf * 2*2.5 / (2 + 1.5)
        expected = self.bm.idf("cat") * 2 * 2.5 / (2 + 1.5)
        self.assertAlmostEqual(self.bm.scores(["cat"])[0], expected)

    def test_absent_term_and_unique_query_terms(self):
        self.assertEqual(self.bm.scores(["zzz"]), {})
        self.assertEqual(self.bm.scores(["dog", "dog"]), self.bm.scores(["dog"]))


def make_index() -> Index:
    def resume(rid, key, skills, text, years=None):
        return Resume(rid, key, "Dev", skills, years, [Chunk(rid + ":0", rid, "experience", text)])
    return Index([
        resume("a", "p1", ["Python"], "python python backend", 5),
        resume("b", "p1", ["Python", "Django"], "python django backend api", 2),   # same person as a
        resume("c", None, ["Django", "Docker"], "django docker deployment", 1),
        resume("d", None, ["Java"], "java spring", None),
    ])


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.index = make_index()
        self.query = understand("We need Python and Django, Postgres is a plus", SKILLS)

    def test_matched_and_missing(self):
        self.assertEqual(self.query.skills, ["Python", "Django", "PostgreSQL"])
        matched, missing = skill_match(self.query.skills, ["django", "Docker", "Python"])
        self.assertEqual(matched, ["Python", "Django"])
        self.assertEqual(missing, ["PostgreSQL"])

    def test_dedup_by_person_keeps_best(self):
        out = run_search(self.query, RANKERS["keyword"], self.index, 10, None)
        ids = [r["resume_id"] for r in out["results"]]
        self.assertEqual(ids, ["b", "c"])  # a is dropped: same person as b, but fewer matches
        self.assertEqual(out["results"][0]["rank"], 1)
        self.assertEqual(out["results"][0]["missing_terms"], ["PostgreSQL"])

    def test_bm25_and_highlight(self):
        out = run_search(self.query, RANKERS["bm25"], self.index, 10, None)
        first = out["results"][0]
        h = first["highlights"][0]
        marked = [h["text"][s:e].lower() for s, e in h["spans"]]
        self.assertTrue(marked and all(m in ("python", "django") for m in marked))

    def test_filter_min_experience(self):
        out = run_search(self.query, RANKERS["keyword"], self.index, 10, {"min_experience_years": 2})
        # b has 2 years (passes); c has 1 (dropped); a is a duplicate of b
        self.assertEqual([r["resume_id"] for r in out["results"]], ["b"])

    def test_filter_unknown_experience_passes(self):
        out = run_search(understand("Java", SKILLS), RANKERS["bm25"], self.index, 10, {"min_experience_years": 5})
        self.assertEqual([r["resume_id"] for r in out["results"]], ["d"])  # d has unknown experience


class HybridTest(unittest.TestCase):
    def test_mix(self):
        bm25 = {"a": 10.0, "b": 5.0}            # normalised: a=1, b=0.5, c=0
        encoder = {"a": 0.2, "b": 0.6, "c": 0.4}  # normalised: a=0, b=1, c=0.5
        out = mix(bm25, encoder, 0.5)
        self.assertAlmostEqual(out["a"], 0.5)
        self.assertAlmostEqual(out["b"], 0.75)
        self.assertAlmostEqual(out["c"], 0.25)
        self.assertEqual(mix(bm25, encoder, 1.0)["a"], 1.0)   # alpha=1: BM25 only
        self.assertEqual(mix(bm25, encoder, 0.0)["b"], 1.0)   # alpha=0: encoder only

    def test_encoder_rankers_hidden_without_vectors(self):
        index = make_index()  # no encoder
        self.assertFalse(RANKERS["encoder"].available(index))
        self.assertFalse(RANKERS["hybrid"].available(index))
        self.assertTrue(RANKERS["bm25"].available(index))


class LtrTest(unittest.TestCase):
    def setUp(self):
        self.index = make_index()
        self.query = understand("We need Python and Django, Postgres is a plus", SKILLS)

    def test_features_by_hand(self):
        ids, x = candidate_features(self.query, self.index)
        row = dict(zip(FEATURES, x[ids.index("b")]))  # b lists Python and Django: 2 of 3 skills
        self.assertEqual((row["matched"], row["missing"]), (2.0, 1.0))
        self.assertAlmostEqual(row["coverage"], 2 / 3)
        self.assertEqual(row["bm25"], 1.0)  # best BM25 in the candidate set after min-max

    def test_score_is_weights_times_standardised_features(self):
        ranker = LtrRanker()
        ranker.model = {"features": ["matched", "bm25"], "mean": [1, 0], "std": [2, 1], "weights": [1, 0]}
        scores = ranker.score(self.query, self.index)
        self.assertAlmostEqual(scores["b"], (2 - 1) / 2)
        self.assertAlmostEqual(scores["a"], 0.0)  # one matched skill = the mean
        self.assertNotIn("d", scores)  # no skill, no bm25 hit: not a candidate

    def test_hidden_without_weights(self):
        ranker = LtrRanker()
        ranker.model = None
        self.assertFalse(ranker.available(self.index))


if __name__ == "__main__":
    unittest.main()
