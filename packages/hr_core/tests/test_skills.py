import unittest
from pathlib import Path

from hr_core.skills import extract_skills, load_skills

INDEX = load_skills(Path(__file__).resolve().parents[3] / "configs" / "skills.json")


def skills(text: str) -> list[str]:
    return extract_skills(text, INDEX)


class SkillsTest(unittest.TestCase):
    def test_synonyms_and_order(self):
        self.assertEqual(skills("JS, TypeScript, k8s, Postgres and ReactJS"),
                         ["JavaScript", "TypeScript", "Kubernetes", "PostgreSQL", "React"])
        self.assertEqual(skills("Python, python and Python3"), ["Python"])

    def test_special_names(self):
        self.assertEqual(skills("C++, C#, .NET, Node.js, Vue.js"), ["C++", "C#", ".NET", "Node.js", "Vue.js"])
        self.assertEqual(skills("ASP.NET Core"), ["ASP.NET"])
        self.assertEqual(skills("JavaScript only"), ["JavaScript"])  # not Java

    def test_ambiguous_names_need_clear_form(self):
        for text in ("I will go to the office", "Good results", "R&D department", "Grade C student",
                     "rust on the car"):
            self.assertEqual(skills(text), [], text)
        self.assertEqual(skills("Languages: Python, R, Go"), ["Python", "R", "Go"])
        self.assertEqual(skills("C/C++ and Golang"), ["C", "C++", "Go"])


if __name__ == "__main__":
    unittest.main()
