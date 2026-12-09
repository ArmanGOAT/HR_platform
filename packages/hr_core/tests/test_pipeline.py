import unittest
from pathlib import Path
from unittest import mock

from hr_core import extract
from hr_core.pipeline import process_resume
from hr_core.skills import load_skills

from test_extract import make_pdf

INDEX = load_skills(Path(__file__).resolve().parents[3] / "configs" / "skills.json")
LINES = [
    "John Carter", "Backend Developer | john.carter@example.com | +1 415 555 2671", "",
    "Summary", "Software engineer with experience in building web services and APIs.",
    "Experience", "Worked in a team on projects, developed services with Python and PostgreSQL.",
    "Education", "State University, bachelor degree",
]


class PipelineTest(unittest.TestCase):
    def test_ready_pdf(self):
        r = process_resume(make_pdf(LINES), "pdf", "secret", INDEX)
        self.assertEqual((r.status, r.error, r.language, r.supported), ("ready", None, "en", True))
        self.assertIsNotNone(r.person_key)
        self.assertTrue(r.name_found)
        self.assertNotIn("Carter", r.text)
        self.assertNotIn("example.com", r.text)
        self.assertIn("Python", r.skills)
        self.assertIn("experience", [c.section for c in r.chunks])

    def test_failures(self):
        self.assertEqual(process_resume(b"junk", "pdf", "s", INDEX).error, "broken_file")
        with mock.patch.object(extract, "ocr_available", return_value=False):  # scans stay needs_ocr
            self.assertEqual(process_resume(b"\x89PNG", "png", "s", INDEX).error, "needs_ocr")
            self.assertEqual(process_resume(make_pdf(["1 2"]), "pdf", "s", INDEX).error, "needs_ocr")


if __name__ == "__main__":
    unittest.main()
