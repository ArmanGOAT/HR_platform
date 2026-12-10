# hr_core

Shared preprocessing for the online (ingest, search) and offline (training) branches, so a resume is processed identically in both.

## Modules (`hr_core/`)
- `extract.py` — text from PDF (pypdf) and DOCX (python-docx); scans and images (PNG/JPG) go through Tesseract OCR (`eng+rus`, PyMuPDF renders pages at 250 dpi, at most 5 pages, 25 s limit); `ocr_used` is set. Raises `ExtractError` on broken files.
- `language.py` — `detect_language(text)` returns `en`, `ru`, `uz` or `unknown` (script share plus small word lists).
- `contacts.py` — regexes and replacement of e-mails, links, @usernames and phones.
- `names.py` — finds the name in the first lines (and the e-mail) and replaces it everywhere.
- `anonymize.py` — `anonymize(text)`, `person_key(text, secret)`; also removes birth date, gender, address, References sections.
- `chunking.py` — `split_sections(text)`: summary / experience / project / education / skills / other (DB/API contract).
- `skills.py` — `load_skills(path)`, `extract_skills(text, index)`.
- `encoder.py` — numpy-only inference of our encoder (`load(path).encode(texts)`), used by the search service; training is in `offline/train`.
- `tokenize.py` — tokenizer shared by BM25, highlights and the encoder.
- `pipeline.py` — `process_resume(data, kind, secret, skills)`.

## One call per resume
```python
from hr_core.pipeline import process_resume
from hr_core.skills import load_skills

index = load_skills("configs/skills.json")           # load once
result = process_resume(pdf_bytes, "pdf", secret, index)
# result.status "ready" | "failed" (error: needs_ocr when OCR is not available, empty_text, broken_file)
# result.text (anonymized), result.chunks, result.skills, result.language, result.person_key
```
Steps: extract text (OCR for scans), stop if there is still no text, `person_key` on the raw text, anonymize, detect language, split into chunks, find skills.

Install `pip install ./packages/hr_core[extract,ocr]` for PDF/DOCX and OCR (OCR also needs the `tesseract` program with the `eng` and `rus` data, as in the ingest image); the search service installs it without the extra.

## `configs/skills.json`
A plain object `{"canonical name": ["synonym", ...]}`. Matching is case-insensitive by default. Ambiguous short terms (Go, Swift, Dart, Rust, Ruby, Java, Spark, ML, JS, TS, REST ...) are matched case-sensitively; `C` and `R` only inside a list (`Python, R, SQL`, `C/C++`). The list of case-sensitive terms is `STRICT_TERMS` in `skills.py`. The market radar can reuse the file.

## Privacy rules
- Original files and raw text are never logged or committed; only anonymized text is stored.
- `person_key` is an HMAC of the first e-mail or phone, computed on the raw text; the secret is a parameter, the library never reads environment variables.
- Names, e-mails, phones, links, @usernames, addresses, birth date, age, gender, marital status, nationality and References sections are removed. The name heuristic is best-effort, so treat the output as personal data anyway.
- Tests use made-up people only.
