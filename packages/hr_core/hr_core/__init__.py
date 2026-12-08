"""hr_core — one preprocessing code path for both branches (docs/ARCHITECTURE.md, 6.3 and 9).

Ingest, Search and the offline scripts import the same functions, so a resume is cleaned
and cut into chunks exactly the same way during training and in the demo.

Implemented:
    extract    — text from PDF / DOCX (needs the `extract` extra)
    language   — detect en / ru / uz / unknown
    contacts   — e-mail, phone, link patterns
    names      — find and replace a person's name
    anonymize  — remove personal data; compute person_key
    chunking   — split a resume into sections (summary, experience, project, education, skills, other)
    skills     — skill dictionary (configs/skills.json) and skill extraction
    pipeline   — process_resume(): the one call per resume

Planned:
    tokenize   — the tokenizer used by every ranker (another teammate)
"""

__version__ = "0.1.0"
