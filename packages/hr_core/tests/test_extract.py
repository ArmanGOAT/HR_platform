import io
import unittest

from docx import Document

from hr_core.extract import ExtractError, extract_text


def make_pdf(lines: list[str]) -> bytes:
    """A tiny valid one-page PDF with the given lines of text."""
    body = "BT /F1 12 Tf 50 750 Td 14 TL " + " T* ".join(f"({t}) Tj" for t in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(body)} >>\nstream\n{body}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{obj}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


class ExtractTest(unittest.TestCase):
    def test_pdf_with_text(self):
        pdf = make_pdf(["John Carter", "Python developer with five years of experience in web services"])
        r = extract_text(pdf, "pdf")
        self.assertTrue(r.has_text_layer)
        self.assertEqual(r.pages, 1)
        self.assertIn("Python developer", r.text)

    def test_pdf_without_letters_is_a_scan(self):
        self.assertFalse(extract_text(make_pdf(["12 34"]), "pdf").has_text_layer)

    def test_docx_paragraphs_and_tables(self):
        doc = Document()
        doc.add_paragraph("Dilnoza Karimova")
        doc.add_table(rows=1, cols=2).rows[0].cells[0].text = "Skills table cell"
        buf = io.BytesIO()
        doc.save(buf)
        r = extract_text(buf.getvalue(), "docx")
        self.assertIn("Dilnoza Karimova", r.text)
        self.assertIn("Skills table cell", r.text)

    def test_images_have_no_text_layer(self):
        for kind in ("png", "jpg"):
            self.assertFalse(extract_text(b"\x89PNG....", kind).has_text_layer)

    def test_garbage_raises_extract_error(self):
        for kind in ("pdf", "docx", "exe"):
            with self.assertRaises(ExtractError):
                extract_text(b"garbage bytes", kind)


if __name__ == "__main__":
    unittest.main()
