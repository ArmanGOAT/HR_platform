import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contacts import clean_text, replace_spans  # noqa: E402


class Positive(unittest.TestCase):
    def check(self, src: str, expected: str, key: str) -> None:
        out, counts = clean_text(src)
        self.assertEqual(out, expected)
        self.assertEqual(counts, {key: 1})

    def test_email(self):
        self.check("hr: jobs.team@company.uz", "hr: [EMAIL]", "email")

    def test_tme_links(self):
        self.check("https://t.me/some_hr", "[CONTACT]", "tg_link")
        self.check("пишите t.me/some_hr.", "пишите [CONTACT].", "tg_link")
        self.check("telegram.me/some_hr", "[CONTACT]", "tg_link")
        self.check("tg://resolve?domain=some_hr", "[CONTACT]", "tg_link")

    def test_other_urls(self):
        self.check("см. https://company.uz/jobs?id=5, там", "см. [LINK], там", "link")
        self.check("www.company.uz/careers", "[LINK]", "link")

    def test_username(self):
        self.check("писать @some_hr_", "писать [CONTACT]", "username")

    def test_phones(self):
        for p in ["+998 90 123 45 67", "+998901234567", "998901234567", "90 123-45-67",
                  "(90) 123 45 67", "+998 (90) 123-45-67", "+7 999 123-45-67"]:
            with self.subTest(p=p):
                self.check(f"тел: {p}.", "тел: [PHONE].", "phone")

    def test_bare_mobile(self):
        self.check("Тел: 901234567", "Тел: [PHONE]", "phone")
        self.check("931234567,", "[PHONE],", "phone")

    def test_spans_utf16(self):
        # The emoji takes two UTF-16 units, so the span starts at 10, not 9.
        out, n = replace_spans("🔥 Пишите Анне", [(10, 4)])
        self.assertEqual((out, n), ("🔥 Пишите [CONTACT]", 1))
        out, counts = clean_text("🔥 Пишите Анне", [(10, 4)])
        self.assertEqual(counts, {"hidden_contact": 1})

    def test_spans_overlap_and_range(self):
        self.assertEqual(replace_spans("abcdef", [(1, 3), (2, 2), (50, 2)]), ("a[CONTACT]ef", 1))

    def test_idempotent(self):
        once, _ = clean_text("a@b.uz +998901234567 @some_hr")
        self.assertEqual(clean_text(once), (once, {}))


class Negative(unittest.TestCase):
    def test_unchanged(self):
        samples = [
            "1 500 000 сум", "от 5 000 000 до 8 000 000", "$1500-2000", "1500$",
            "10 000 000 so'm", "от 12 000 000 до 20 000 000 сум", "2018-2024", "15000000", "100000000", "1234567890",
            "3+ года опыта", "2-3 years", "C++, C#, .NET, Node.js, ASP.NET",
            "#python #middle #remote", "5 @ 10", "ЗП 1 500 000 000 сум",
            "Ищем разработчика с опытом работы от 3 лет. Офис в Ташкенте.",
            "We are hiring a Python developer. Remote is possible.",
            "Biz Toshkentdagi kompaniyaga dasturchi qidiryapmiz. Maosh 8 000 000 so'm.",
        ]
        for s in samples:
            with self.subTest(s=s):
                self.assertEqual(clean_text(s), (s, {}))


class FullPost(unittest.TestCase):
    def test_vacancy(self):
        src = (
            "🔥 Python Developer (Middle)\n"
            "Зарплата: от 8 000 000 до 12 000 000 сум, $1500-2000\n"
            "Опыт 3+ года, стек: Python, C++, Node.js\n"
            "Резюме: hr@acme.uz или @acme_hr\n"
            "Тел: +998 90 123 45 67\n"
            "#python #middle #remote"
        )
        expected = (
            "🔥 Python Developer (Middle)\n"
            "Зарплата: от 8 000 000 до 12 000 000 сум, $1500-2000\n"
            "Опыт 3+ года, стек: Python, C++, Node.js\n"
            "Резюме: [EMAIL] или [CONTACT]\n"
            "Тел: [PHONE]\n"
            "#python #middle #remote"
        )
        out, counts = clean_text(src)
        self.assertEqual(out, expected)
        self.assertEqual(counts, {"email": 1, "username": 1, "phone": 1})


class Resume(unittest.TestCase):
    def test_broken_last_line(self):
        import json
        import tempfile
        from collect_telegram import ensure_trailing_newline, last_saved_id
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.jsonl"
            path.write_text('{"id": 3}\n{"id": 7}\n{"id": 9, "te', encoding="utf-8")
            self.assertEqual(last_saved_id(path), 7)
            ensure_trailing_newline(path)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": 10}) + "\n")
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(json.loads(lines[-1]), {"id": 10})
            self.assertEqual(last_saved_id(path), 10)


if __name__ == "__main__":
    unittest.main()
