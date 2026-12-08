"""Tests with made-up data only: no network, no embedding model."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

TOOL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL_DIR))

import build_pack as bp  # noqa: E402
import merge_labels as ml  # noqa: E402
import select_vacancies as sv  # noqa: E402
from hr_core.skills import build_index  # noqa: E402

INDEX = build_index({"Python": ["python"], "Django": ["django"], "SQL": ["sql"]})
ENGLISH = ("We are hiring a backend engineer to join our team. You will build services with "
           "Python and Django, design SQL schemas, review code and work with product managers. "
           "We offer remote work, a friendly team, flexible hours and a good salary every month. "
           "Send your resume today.")


def post(vacancy_id, text, date="2025-01-01"):
    return {"vacancy_id": vacancy_id, "date": date, "text": text}


class SelectTests(unittest.TestCase):
    def test_filters(self):
        posts = [
            post("a:1", ENGLISH),
            post("a:2", "Ищем разработчика Python и Django, пишите нам. " * 10),  # not English
            post("a:3", "We are looking for a developer who knows Python and Django, to join our friendly team in the office."),  # too short
            post("a:4", "Join our friendly company. " * 15 + "We use Python."),  # 1 skill
        ]
        kept, counts = sv.filter_posts(posts, INDEX)
        self.assertEqual([p["vacancy_id"] for p in kept], ["a:1"])
        self.assertEqual(counts["English"], 3)
        self.assertEqual(counts[">= 40 words"], 2)
        self.assertEqual(kept[0]["skills"], ["Python", "Django", "SQL"])

    def test_duplicates_keep_earliest(self):
        a = post("a:1", ENGLISH, "2025-02-01")
        b = post("b:9", "  " + ENGLISH.upper(), "2025-01-01")
        c = post("c:3", "Totally different text. " + ENGLISH)
        kept = sv.drop_duplicates([a, b, c])
        self.assertEqual(sorted(p["vacancy_id"] for p in kept), ["b:9", "c:3"])

    def test_selection_is_stable_when_excluding(self):
        posts = [post(f"ch:{i}", "x") for i in range(30)]
        full = sv.select(posts, 10, 3, seed=1, exclude=set())
        self.assertEqual([p["split"] for p in full], ["dev"] * 3 + ["test"] * 7)
        dropped = full[5]["vacancy_id"]
        again = sv.select(posts, 10, 3, seed=1, exclude={dropped})
        expected = [p["vacancy_id"] for p in full if p["vacancy_id"] != dropped]
        self.assertEqual([p["vacancy_id"] for p in again][:9], expected)
        self.assertNotIn(dropped, [p["vacancy_id"] for p in again])


class RankerTests(unittest.TestCase):
    RESUMES = [
        {"id": "r3", "skills": ["Python", "SQL"], "text": "python developer sql"},
        {"id": "r1", "skills": ["Python", "SQL"], "text": "python and sql engineer"},
        {"id": "r2", "skills": ["Python"], "text": "python only"},
        {"id": "r4", "skills": ["Figma"], "text": "designer who uses figma and photoshop"},
    ]

    def test_keyword_order_and_zero_skip(self):
        ranked = bp.rank_keyword(["Python", "SQL", "Django"], self.RESUMES, depth=10)
        self.assertEqual(ranked, ["r1", "r3", "r2"])  # tie r1/r3 by id, r4 has score 0
        self.assertEqual(bp.rank_keyword(["Python", "SQL"], self.RESUMES, depth=1), ["r1"])

    def test_bm25_sanity(self):
        resumes = self.RESUMES + [{"id": "r5", "skills": [], "text": "accountant [NAME] taxes"},
                                  {"id": "r6", "skills": [], "text": "cook and driver"}]
        rank = bp.make_bm25_ranker(resumes)
        ranked = rank("Looking for a designer, Figma", 5)
        self.assertEqual(ranked[0], "r4")
        self.assertNotIn("r6", ranked)  # score 0 is skipped

    def test_tokenize_removes_tags(self):
        self.assertEqual(bp.tokenize("Hi [NAME] C++ and C#"), ["hi", "c++", "and", "c#"])

    def test_rank_by_vectors_uses_best_chunk(self):
        chunks = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8], [0.0, 3.0]])
        owners = ["a", "a", "b", "c"]
        vacancy = np.array([0.0, 2.0])
        # a: best chunk cosine 1.0, c: 1.0, b: 0.8
        self.assertEqual(bp.rank_by_vectors(vacancy, chunks, owners, 10), ["a", "c", "b"])
        self.assertEqual(bp.rank_by_vectors(vacancy, chunks, owners, 2), ["a", "c"])


class PoolTests(unittest.TestCase):
    def test_build_pool_union_and_ranks(self):
        pool = bp.build_pool({"keyword": ["a", "b"], "bm25": ["b", "c"], "embeddings": ["c"]})
        self.assertEqual(pool, {"a": {"keyword": 1}, "b": {"keyword": 2, "bm25": 1},
                                "c": {"bm25": 2, "embeddings": 1}})

    def test_assign_five_labelers(self):
        ids = [f"v{i}" for i in range(50)]
        sizes = {v: 10 + (i * 7) % 25 for i, v in enumerate(ids)}
        labelers = ["a", "b", "c", "d", "e"]
        result = bp.assign(ids, sizes, labelers, 5)
        self.assertEqual(set(result), set(ids))
        doubles = [v for v in ids if len(result[v]) == 2]
        self.assertEqual(len(doubles), 10)
        for v in doubles:
            self.assertNotEqual(result[v][0], result[v][1])
        load = {name: 0 for name in labelers}
        for v, names in result.items():
            for name in names:
                load[name] += sizes[v]
        self.assertLessEqual(max(load.values()) - min(load.values()), max(sizes.values()))

    def test_assign_one_labeler_has_no_doubles(self):
        result = bp.assign(["v0", "v1", "v2"], {"v0": 5, "v1": 5, "v2": 5}, ["a"], 5)
        self.assertEqual(result, {"v0": ["a"], "v1": ["a"], "v2": ["a"]})


class TemplateTests(unittest.TestCase):
    def test_fill_template_escapes_every_less_than(self):
        pack = {"text": "bad </script><!-- <b>x</b>"}
        html = bp.fill_template("<script>__PACK__</script>", pack)
        inserted = html[len("<script>"):-len("</script>")]
        self.assertNotIn("<", inserted)  # no "<" from the data remains
        self.assertEqual(html.count("</script>"), 1)
        self.assertEqual(json.loads(inserted), pack)  # JSON.parse restores "<"

    def test_placeholder_must_appear_once(self):
        with self.assertRaises(AssertionError):
            bp.fill_template("no placeholder", {})
        with self.assertRaises(AssertionError):
            bp.fill_template("__PACK__ __PACK__", {})

    def test_real_template_has_one_placeholder(self):
        text = (TOOL_DIR / "labeling.html").read_text(encoding="utf-8")
        self.assertEqual(text.count("__PACK__"), 1)


class MergeTests(unittest.TestCase):
    def test_kappa_perfect(self):
        self.assertAlmostEqual(ml.weighted_kappa([(0, 0), (1, 1), (2, 2), (2, 2)]), 1.0)

    def test_kappa_hand_computed(self):
        # pairs: (0,0) (1,1) (2,2) (2,1); n = 4
        # rater A grades: 0:1, 1:1, 2:2 -> 0.25, 0.25, 0.5
        # rater B grades: 0:1, 1:2, 2:1 -> 0.25, 0.5, 0.25
        # only (2,1) disagrees, weight 0.5: observed = 0.5 * 1/4 = 0.125
        # expected = sum over i,j of w * pA(i) * pB(j):
        #   (0,1) w.5: .25*.5=.125 -> .0625   (0,2) w1: .25*.25=.0625 -> .0625
        #   (1,0) w.5: .25*.25=.0625 -> .03125 (1,2) w.5: .25*.25=.0625 -> .03125
        #   (2,0) w1: .5*.25=.125 -> .125      (2,1) w.5: .5*.5=.25 -> .125
        #   total = .4375
        # kappa = 1 - .125 / .4375 = 1 - 2/7 = 5/7
        pairs = [(0, 0), (1, 1), (2, 2), (2, 1)]
        self.assertAlmostEqual(ml.weighted_kappa(pairs), 5 / 7)

    def test_kappa_none_cases(self):
        self.assertIsNone(ml.weighted_kappa([]))
        self.assertIsNone(ml.weighted_kappa([(1, 1), (1, 1)]))  # expected disagreement is 0

    def test_latest_file_per_labeler(self):
        files = [("a1.json", {"labeler": "aziz", "exported_at": "2025-01-01T10:00:00Z"}),
                 ("a2.json", {"labeler": "aziz", "exported_at": "2025-01-02T10:00:00Z"}),
                 ("d.json", {"labeler": "dilnoza", "exported_at": "2025-01-01T09:00:00Z"})]
        best = ml.latest_file_per_labeler(files)
        self.assertEqual(best["aziz"][0], "a2.json")
        self.assertEqual(set(best), {"aziz", "dilnoza"})

    def test_merge_takes_lower_label_and_lists_conflicts(self):
        judgments = {("v1", "r1"): {"aziz": 2},
                     ("v1", "r2"): {"aziz": 2, "dilnoza": 2},
                     ("v1", "r3"): {"aziz": 2, "dilnoza": 1}}
        final, conflicts = ml.merge(judgments)
        self.assertEqual(final, {("v1", "r1"): 2, ("v1", "r2"): 2, ("v1", "r3"): 1})
        self.assertEqual(conflicts, [{"vacancy_id": "v1", "resume_id": "r3",
                                      "labels": {"aziz": 2, "dilnoza": 1}}])

    def test_collect_ignores_unassigned_and_invalid(self):
        pool = {"vacancies": {"v1": {"labelers": ["aziz"], "candidates": {"r1": {}, "r2": {}}}}}
        data = {"labels": [{"vacancy_id": "v1", "resume_id": "r1", "label": 1},
                           {"vacancy_id": "v1", "resume_id": "r2", "label": 5},
                           {"vacancy_id": "v1", "resume_id": "r9", "label": 1},
                           {"vacancy_id": "v2", "resume_id": "r1", "label": 1}]}
        judgments, ignored = ml.collect_judgments({"aziz": ("f", data)}, pool)
        self.assertEqual(judgments, {("v1", "r1"): {"aziz": 1}})
        self.assertEqual(ignored["aziz"], 3)


if __name__ == "__main__":
    unittest.main()
