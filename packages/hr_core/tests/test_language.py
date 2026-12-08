import unittest

from hr_core.language import detect_language

EN = "Software engineer with experience in building web services. Worked in a team on projects and developed APIs."
RU = "Опытный разработчик программного обеспечения, работал в команде над проектами и создавал сервисы для клиентов."
UZ_LAT = "Dasturchi sifatida 3 yil ish tajribasi bor. Loyiha ustida jamoa bilan ishladim va ma'lumotlar bazasi yaratdim."
UZ_CYR = "Дастурчи сифатида уч йил тажрибага эгаман. Мен ўзбек тилида сўзлашаман ва қизиқишларим кўп, ҳамкорлик қиламан."


class LanguageTest(unittest.TestCase):
    def test_languages(self):
        self.assertEqual(detect_language(EN), "en")
        self.assertEqual(detect_language(RU), "ru")
        self.assertEqual(detect_language(UZ_LAT), "uz")
        self.assertEqual(detect_language(UZ_CYR), "uz")

    def test_short_is_unknown(self):
        self.assertEqual(detect_language("Python developer"), "unknown")

    def test_mixed_follows_majority(self):
        self.assertEqual(detect_language(EN + " " + EN + " " + RU[:40]), "en")
        self.assertEqual(detect_language(RU + " " + RU + " Python SQL Docker"), "ru")


if __name__ == "__main__":
    unittest.main()
