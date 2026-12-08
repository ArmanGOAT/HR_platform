import unittest

from hr_core.chunking import split_sections


class ChunkingTest(unittest.TestCase):
    def test_headers_and_preamble(self):
        text = ("John Carter\nBackend developer\n\nWork Experience:\nAcme 2021 - Present\n\n"
                "PROJECTS\nShop API\n\nEducation\nMIT\n\nTechnical Skills\nPython\n\nLanguages\nEnglish")
        got = [(c.section, c.text.split("\n")[0]) for c in split_sections(text)]
        self.assertEqual(got, [("summary", "John Carter"), ("experience", "Acme 2021 - Present"),
                               ("project", "Shop API"), ("education", "MIT"),
                               ("skills", "Python"), ("other", "English")])

    def test_empty_chunks_dropped_and_sentences_are_not_headers(self):
        chunks = split_sections("Skills\n\nExperience\nI have good experience in sales and support work")
        self.assertEqual([c.section for c in chunks], ["experience"])

    def test_long_section_is_split(self):
        body = "\n".join("word " * 20 for _ in range(30))  # 600 words
        chunks = split_sections("Experience\n" + body)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertTrue(all(c.section == "experience" and len(c.text.split()) <= 250 for c in chunks))


if __name__ == "__main__":
    unittest.main()
