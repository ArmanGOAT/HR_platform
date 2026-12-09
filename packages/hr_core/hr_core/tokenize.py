"""Tokenizer for search: lowercase words, keeps c++, c#, .net, node.js; drops anonymization tags."""
import re

# [EMAIL], [PHONE], [NAME 1] ... are placeholders from anonymization, not words
_TAG = re.compile(r"\[[A-Z][A-Z_ 0-9]*\]")
# optional leading dot (.net), word, dotted parts (node.js), trailing + or # (c++, c#)
_TOKEN = re.compile(r"\.?[^\W_]+(?:\.[^\W_]+)*(?:\+\+|\+|#)?")

STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the to was we will with you your "
    "our us this these those who which not but can able etc".split()
)


def token_spans(text: str) -> list[tuple[int, int, str]]:
    """(start, end, token) for every token; offsets point into the original text."""
    text = _TAG.sub(lambda m: " " * len(m.group(0)), text)  # blank out tags, keep offsets
    result = []
    for m in _TOKEN.finditer(text):
        token = m.group(0).lower()
        if token.startswith(".") and token != ".net":
            token = token[1:]
        if token not in STOPWORDS:
            result.append((m.start(), m.end(), token))
    return result


def tokenize(text: str) -> list[str]:
    return [token for _, _, token in token_spans(text)]
