"""Validation of ISBNs typed in manually (BR-03, A7).

Uses the unchanged Module 4 checksum and conversion functions (R10, R11, R14),
so a manual ISBN is valid exactly when the ingestion rules would call it valid.
Only simple formatting is applied (spaces, hyphens, final x). The ingestion
repairs (padding, scientific notation, .0) are deliberately not applied: a
person can correct what they typed, so an invalid value is rejected instead.
"""

import re

from app.ingestion.loader import load_module4_engine

_engine = load_module4_engine()


class InvalidIsbn(ValueError):
    pass


def clean_manual_isbn(raw):
    """Return (isbn_10, isbn_13) for a valid ISBN, or raise InvalidIsbn."""
    s = re.sub(r"[\s\-]", "", raw)
    if s.endswith("x"):
        s = s[:-1] + "X"
    if len(s) == 10:
        if not _engine.isbn10_valid(s):
            raise InvalidIsbn("Not a valid ISBN-10: check the digits and the check digit.")
        return s, _engine.to13(s)
    if len(s) == 13:
        if s.startswith("9790"):
            raise InvalidIsbn("Values beginning 9790 are ISMNs (music), not ISBNs.")
        if not _engine.isbn13_valid(s):
            raise InvalidIsbn("Not a valid ISBN-13: it must start with 978 or 979 and have a correct check digit.")
        return _engine.to10(s), s
    raise InvalidIsbn("An ISBN has 10 or 13 characters after removing spaces and hyphens.")
