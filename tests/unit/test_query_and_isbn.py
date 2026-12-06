"""Unit tests for the search helpers and manual ISBN validation (no database)."""

import pytest

from app.services.isbn import InvalidIsbn, clean_manual_isbn
from app.services.query import isbn_candidate, like_pattern, page_envelope, word_conditions


def test_like_pattern_escapes_wildcards_and_backslashes():
    assert like_pattern("50%_off\\") == "%50\\%\\_off\\\\%"


@pytest.mark.parametrize("text, expected", [
    ("0-439-02348-3", "0439023483"),
    ("978 0 439 02348 1", "9780439023481"),
    ("031200009x", "031200009X"),
    ("hunger", None),
    ("12345", None),
    ("", None),
    (None, None),
])
def test_isbn_candidate(text, expected):
    assert isbn_candidate(text) == expected


def test_word_conditions_bind_every_value():
    params = {}
    clauses = word_conditions("Hunger -720 0439023483", ["b.title"], params, "q",
                              year_column="b.publication_year", isbn_columns=["b.isbn_10_clean"])
    assert len(clauses) == 3
    sql = " ".join(clauses)
    assert "Hunger" not in sql and "720" not in sql and "0439" not in sql      # values are parameters only
    assert params["qy1"] == -720 and params["qi2"] == "0439023483"


def test_page_envelope():
    assert page_envelope([], 3, 25, 51) == {"items": [], "page": 3, "page_size": 25, "total": 51, "total_pages": 3}
    assert page_envelope([], 1, 25, 0)["total_pages"] == 0


@pytest.mark.parametrize("raw, expected", [
    ("0306406152", ("0306406152", "9780306406157")),
    ("0-306-40615-2", ("0306406152", "9780306406157")),
    ("978-0-306-40615-7", ("0306406152", "9780306406157")),
    ("031200009x", ("031200009X", "9780312000097")),
])
def test_valid_manual_isbns(raw, expected):
    assert clean_manual_isbn(raw) == expected


@pytest.mark.parametrize("raw", ["0306406153", "9780306406158", "9790439139601", "306406152", "03064061520",
                                 "9.78043902348e+12", "0439139600.0"])
def test_invalid_manual_isbns(raw):
    with pytest.raises(InvalidIsbn):
        clean_manual_isbn(raw)
