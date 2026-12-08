import unittest

from hr_core.anonymize import anonymize, person_key


def clean(text: str) -> str:
    return anonymize(text).text


class ContactsTest(unittest.TestCase):
    def test_every_replacement_type(self):
        r = anonymize("Mail: john@example.com\nhttps://github.com/jc linkedin.com/in/jc t.me/jc_dev @jc_dev\n"
                      "+998 90 123 45 67, 901234567, +1 (415) 555 2671\nAddress: 5 Main St, Tashkent")
        for tag in ("[EMAIL]", "[LINK]", "[CONTACT]", "[PHONE]", "[ADDRESS]"):
            self.assertIn(tag, r.text)
        self.assertEqual(r.counts["phone"], 3)
        for leak in ("example.com", "github", "jc_dev", "90 123", "415", "Main St"):
            self.assertNotIn(leak, r.text)

    def test_normal_content_is_unchanged(self):
        text = ("Skills: C++, C#, .NET, Node.js, ASP.NET Core 8.0\n09/2022 - Present, 2021–2023\n"
                "GPA 3.8, Python 3.12.1, salary 1 500 000\nStudied at Westminster University")
        self.assertEqual(clean(text), text)


class NamesTest(unittest.TestCase):
    def test_header_variants(self):
        for header in ("John Carter", "JOHN CARTER", "John Carter — Backend Developer",
                       "John Carter | Tashkent", "Aziz Rahimov o'g'li"):
            r = anonymize(f"{header}\nPython developer\nJohn Carter worked at Acme. Contact JOHN CARTER, Aziz Rahimov.")
            self.assertTrue(r.name_found, header)
            for word in ("John", "Carter", "JOHN", "Rahimov", "Aziz"):
                if word in header:
                    self.assertNotIn(word, r.text, header)
        self.assertIn("Backend Developer", clean("John Carter — Backend Developer\nx"))
        self.assertNotIn("o'g'li", clean("Aziz Rahimov o'g'li\nAziz Rahimov o'g'li studied"))

    def test_name_only_in_email_and_body(self):
        r = anonymize("Python Developer\ndilnoza.karimova@mail.uz\nDilnoza Karimova led a team. I will build APIs.")
        self.assertNotIn("Dilnoza", r.text)
        self.assertNotIn("Karimova", r.text)
        self.assertTrue(r.name_found)

    def test_title_line_is_not_a_name(self):
        r = anonymize("Python Developer\nMachine Learning Engineer\nWorked at Acme Corp.")
        self.assertFalse(r.name_found)
        self.assertIn("Python Developer", r.text)

    def test_case_sensitive_name_words(self):
        r = anonymize("Will Turner\nwill@example.org\nI will build services. Will Turner led it.")
        self.assertIn("I will build", r.text)
        self.assertNotIn("Turner", r.text)

    def test_leading_words_before_title_or_text(self):
        for first in ("Aziz Rahimov Frontend Developer", "Aziz Rahimov is a developer who loves clean code"):
            r = anonymize(f"{first}\nAziz worked at Acme. Rahimov built APIs.")
            self.assertTrue(r.name_found, first)
            self.assertNotIn("Aziz", r.text)
            self.assertNotIn("Rahimov", r.text)
        self.assertFalse(anonymize("Senior Python Developer with five years of work\nAcme").name_found)

    def test_name_on_two_lines_and_first_name_only(self):
        r = anonymize("JOHN\nSMITH\nPython developer\nJohn Smith built it")
        self.assertNotIn("SMITH", r.text)
        self.assertNotIn("Smith", r.text)
        r = anonymize("Dilnoza\nBackend developer\nDilnoza built it. Dilnoza led a team.")
        self.assertNotIn("Dilnoza", r.text)
        self.assertTrue(r.name_found)
        self.assertFalse(anonymize("Resume\nPython developer").name_found)  # one stop word

    def test_letter_spaced_name_line(self):
        r = anonymize("J O H N  S M I T H\nBackend developer\nJohn Smith built it")
        self.assertTrue(r.name_found)
        self.assertEqual(r.text.split("\n")[0], "[NAME]")
        self.assertNotIn("Smith", r.text)
        self.assertIn("E D U C A T I O N", clean("E D U C A T I O N\nMIT"))  # a spaced header is not a name


class SectionsTest(unittest.TestCase):
    def test_references_dropped(self):
        t = clean("John Carter\nExperience\nAcme 2020\nReferences\nMary Stone +998 90 111 22 33\nCEO of Acme\nEducation\nMIT")
        self.assertIn("References\n[REMOVED]", t)
        self.assertNotIn("Stone", t)
        self.assertNotIn("CEO", t)
        self.assertIn("Education\nMIT", t)

    def test_personal_attributes_removed(self):
        t = clean("Date of birth: 12 May 1995\nGender: Male | Age: 29\nMarital status: Single\n"
                  "Дата рождения: 01.02.1990\nTug'ilgan sana: 1 yanvar 1990\nSkills: Python")
        for leak in ("1995", "Male", "29", "Single", "1990", "yanvar"):
            self.assertNotIn(leak, t)
        self.assertIn("Date of birth: [REMOVED]", t)
        self.assertIn("Skills: Python", t)


class PersonKeyTest(unittest.TestCase):
    def test_key(self):
        a = person_key("Mail John@Example.com", "s1")
        self.assertEqual(a, person_key("john@example.COM", "s1"))
        self.assertNotEqual(a, person_key("john@example.com", "s2"))
        self.assertEqual(person_key("Tel +998 90 123 45 67", "s"), person_key("90 123-45-67", "s"))
        self.assertIsNone(person_key("no contacts here", "s"))
        with self.assertRaises(ValueError):
            person_key("john@example.com", "")


if __name__ == "__main__":
    unittest.main()
