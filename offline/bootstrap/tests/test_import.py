import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from import_telegram import parse_post  # noqa: E402


class ParsePostTest(unittest.TestCase):
    def test_normal_name(self):
        day, post_id = parse_post("John Smith_2022-04-10_1079.pdf")
        self.assertEqual(day, datetime(2022, 4, 10, tzinfo=timezone.utc))
        self.assertEqual(post_id, 1079)

    def test_name_with_underscores(self):
        self.assertEqual(parse_post("a_b_c_2023-01-02_5.pdf")[1], 5)

    def test_no_date(self):
        self.assertIsNone(parse_post("John Smith.pdf"))

    def test_part_file(self):
        self.assertIsNone(parse_post("John Smith_2022-04-10_1079.pdf.part"))

    def test_impossible_date(self):
        self.assertIsNone(parse_post("x_2022-13-45_7.pdf"))


if __name__ == "__main__":
    unittest.main()
