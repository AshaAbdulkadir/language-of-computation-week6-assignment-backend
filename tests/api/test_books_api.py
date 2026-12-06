"""T11, T17, B4, B5: books listing, search, detail, and controlled CRUD."""

from datetime import date

from tests.api.helpers import assert_error

VALID_ISBN10 = "0306406152"          # the standard textbook example ISBN, not in goodbooks-10k
VALID_ISBN10_HYPHENS = "0-306-40615-2"
VALID_ISBN13_OF_IT = "9780306406157"


def ids(response):
    return [item["book_id"] for item in response.json()["items"]]


# ---------------------------------------------------------------- listing and sorting

def test_default_list_is_paginated_and_sorted_by_title(ro_api, ro_sql):
    r = ro_api.get("/api/books")
    assert r.status_code == 200
    body = r.json()
    assert (body["page"], body["page_size"], body["total"], body["total_pages"]) == (1, 25, 10000, 400)
    expected = [row[0] for row in ro_sql.execute("SELECT book_id FROM books ORDER BY lower(title), book_id LIMIT 25")]
    assert ids(r) == expected


def test_paging_is_deterministic_and_pages_do_not_overlap(ro_api):
    first = ids(ro_api.get("/api/books?page=1&page_size=50"))
    again = ids(ro_api.get("/api/books?page=1&page_size=50"))
    second = ids(ro_api.get("/api/books?page=2&page_size=50"))
    assert first == again
    assert not set(first) & set(second)


def test_page_beyond_the_end_is_empty_but_keeps_totals(ro_api):
    body = ro_api.get("/api/books?page=999").json()
    assert body["items"] == [] and body["total"] == 10000 and body["total_pages"] == 400


def test_year_sort_puts_bce_first_and_unknown_years_last(ro_api, ro_sql):
    asc = ro_api.get("/api/books?sort=publication_year&page_size=5").json()["items"]
    assert asc[0]["publication_year"] == -1750
    last_page = ro_api.get("/api/books?sort=publication_year&page_size=100&page=100").json()["items"]
    unknown = ro_sql.execute("SELECT count(*) FROM books WHERE publication_year IS NULL").fetchone()[0]
    assert unknown == 21
    assert [b["publication_year"] for b in last_page[-unknown:]] == [None] * unknown
    desc = ro_api.get("/api/books?sort=publication_year&order=desc&page_size=100&page=100").json()["items"]
    assert [b["publication_year"] for b in desc[-unknown:]] == [None] * unknown   # NULLS LAST both ways


def test_sort_by_book_id_desc(ro_api):
    assert ids(ro_api.get("/api/books?sort=book_id&order=desc&page_size=3")) == [10000, 9999, 9998]


def test_invalid_list_parameters_are_rejected(ro_api):
    for query in ("page=0", "page_size=101", "sort=rating", "order=up", "year=abc", "available=maybe"):
        assert_error(ro_api.get("/api/books?" + query), 422, "validation_error")


# ---------------------------------------------------------------- search (B5)

def test_search_requires_every_word_and_ignores_case(ro_api):
    body = ro_api.get("/api/books?q=HUNGER games&page_size=100").json()
    assert 1 in [b["book_id"] for b in body["items"]]
    for b in body["items"]:
        text = (b["title"] + " " + b["authors"]).lower()
        assert ("hunger" in text or str(b["publication_year"]) == "hunger") and "games" in text


def test_search_words_can_match_different_fields(ro_api):
    # "suzanne" is only in authors, "hunger" only in the title (B5).
    assert 1 in ids(ro_api.get("/api/books?q=suzanne hunger"))


def test_search_isbn_with_hyphens_or_spaces(ro_api):
    for q in ("0-439-02348-3", "0439023483", "978-0-439-02348-1", "9780439023481", "978 0 439 02348 1"):
        assert ids(ro_api.get("/api/books", params={"q": q})) == [1], q


def test_search_by_year_word_and_year_filter(ro_api, ro_sql):
    expected = {r[0] for r in ro_sql.execute("SELECT book_id FROM books WHERE publication_year = -720")}
    assert expected
    by_filter = set(ids(ro_api.get("/api/books?year=-720&page_size=100")))
    assert by_filter == expected
    by_word = set(ids(ro_api.get("/api/books", params={"q": "-720", "page_size": 100})))
    assert expected <= by_word


def test_search_treats_like_wildcards_literally(ro_api, ro_sql):
    for char in ("%", "_"):
        expected = ro_sql.execute(
            "SELECT count(*) FROM books WHERE strpos(lower(title), %s) > 0 OR strpos(lower(authors), %s) > 0",
            (char, char)).fetchone()[0]
        assert ro_api.get("/api/books", params={"q": char}).json()["total"] == expected


def test_search_with_no_matches(ro_api):
    body = ro_api.get("/api/books?q=zzqxqzz").json()
    assert body["total"] == 0 and body["items"] == [] and body["total_pages"] == 0


def test_availability_filter_matches_independent_count(ro_api, ro_sql):
    none_free = ro_sql.execute("""
        SELECT count(*) FROM books b WHERE NOT EXISTS (
            SELECT 1 FROM book_copies c WHERE c.book_id = b.book_id AND NOT EXISTS (
                SELECT 1 FROM loans l WHERE l.copy_id = c.copy_id AND l.returned_on IS NULL))""").fetchone()[0]
    assert none_free == 8
    assert ro_api.get("/api/books?available=false").json()["total"] == none_free
    assert ro_api.get("/api/books?available=true").json()["total"] == 10000 - none_free


# ---------------------------------------------------------------- detail (B4)

def test_imported_book_detail_keeps_raw_fields(ro_api):
    b = ro_api.get("/api/books/1").json()
    assert b["source"] == "csv"
    assert (b["isbn_10"], b["isbn_13"], b["publication_year"]) == ("0439023483", "9780439023481", 2008)
    assert b["raw"]["isbn13"] == "9.78043902348e+12" and b["raw"]["original_publication_year"] == "2008.0"
    assert (b["total_copies"], b["available_copies"]) == (1, 0)
    assert (b["has_loan_history"], b["editable_fields"], b["deletable"]) == (True, [], False)


def test_bce_and_unknown_years(ro_api, ro_sql):
    bce_id, raw = ro_sql.execute(
        "SELECT book_id, original_publication_year FROM books WHERE publication_year = -1750").fetchone()
    b = ro_api.get("/api/books/{}".format(bce_id)).json()
    assert b["publication_year"] == -1750 and b["raw"]["original_publication_year"] == raw
    unknown_id = ro_sql.execute("SELECT min(book_id) FROM books WHERE publication_year IS NULL").fetchone()[0]
    assert ro_api.get("/api/books/{}".format(unknown_id)).json()["publication_year"] is None


def test_missing_and_invalid_book_ids(ro_api):
    assert_error(ro_api.get("/api/books/999999"), 404, "not_found")
    for bad in ("0", "-1", "abc", "99999999999"):
        assert_error(ro_api.get("/api/books/" + bad), 422, "validation_error")


# ---------------------------------------------------------------- create

def test_create_manual_book_with_one_copy(api, sql, seed_date):
    r = api.post("/api/books", json={"title": "  A Manual Book ", "authors": "A. Writer",
                                      "isbn": VALID_ISBN10_HYPHENS, "publication_year": 2019})
    assert r.status_code == 201
    b = r.json()
    assert r.headers["location"] == "/api/books/{}".format(b["book_id"])
    assert b["book_id"] >= 1000000 and b["source"] == "manual" and b["title"] == "A Manual Book"
    assert (b["isbn_10"], b["isbn_13"]) == (VALID_ISBN10, VALID_ISBN13_OF_IT)
    assert (b["total_copies"], b["available_copies"], b["raw"]) == (1, 1, None)
    assert b["editable_fields"] == ["title", "authors", "isbn", "publication_year"] and b["deletable"] is True
    copy = sql.execute("SELECT acquired_on, is_synthetic FROM book_copies WHERE book_id = %s", (b["book_id"],)).fetchall()
    assert copy == [(seed_date, False)]
    assert sql.execute("SELECT count(*) FROM books").fetchone()[0] == 10001


def test_create_with_979_isbn13_has_no_isbn10(api):
    from app.services.isbn import _engine
    core = "979109063607"
    isbn13 = core + _engine.check_char_13(core)
    b = api.post("/api/books", json={"title": "T", "authors": "A", "isbn": isbn13}).json()
    assert (b["isbn_10"], b["isbn_13"]) == (None, isbn13)


def test_create_without_isbn_or_year(api):
    b = api.post("/api/books", json={"title": "T", "authors": "A"}).json()
    assert (b["isbn_10"], b["isbn_13"], b["publication_year"]) == (None, None, None)


def test_create_rejects_invalid_isbns(api):
    # bad ISBN-10 check digit, bad ISBN-13 check digit, ISMN, too short, interior letter,
    # and a 9-digit ISBN-10 that ingestion would pad but manual entry must not (A7)
    for isbn in ("0306406153", "9780306406158", "9790439139601", "12345", "03064X6152", "043902348"):
        r = api.post("/api/books", json={"title": "T", "authors": "A", "isbn": isbn})
        body = assert_error(r, 422, "validation_error")
        assert body["error"]["details"][0]["field"] == "isbn", isbn


def test_create_rejects_invalid_years(api, seed_date):
    for year in (0, seed_date.year + 1, -3001, 3000):
        body = assert_error(api.post("/api/books", json={"title": "T", "authors": "A", "publication_year": year}),
                            422, "validation_error")
        assert body["error"]["details"][0]["field"] == "publication_year"
    for year in (-3000, -720, seed_date.year):
        assert api.post("/api/books", json={"title": "Y{}".format(year), "authors": "A",
                                            "publication_year": year}).status_code == 201


def test_create_rejects_missing_blank_extra_and_mistyped_fields(api):
    cases = [
        ({"authors": "A"}, "title"),
        ({"title": "   ", "authors": "A"}, "title"),
        ({"title": "T", "authors": ""}, "authors"),
        ({"title": "T", "authors": "A", "copies": 2}, "copies"),
        ({"title": 123, "authors": "A"}, "title"),
        ({"title": "T", "authors": "A", "publication_year": "2019"}, "publication_year"),
        ({"title": "x" * 501, "authors": "A"}, "title"),
    ]
    for payload, field in cases:
        body = assert_error(api.post("/api/books", json=payload), 422, "validation_error")
        assert field in [d["field"] for d in body["error"]["details"]], payload


def test_duplicate_isbns_are_refused(api):
    for isbn in ("0439023483", "978-0-439-02348-1"):          # book 1's ISBN-10 and ISBN-13
        assert_error(api.post("/api/books", json={"title": "T", "authors": "A", "isbn": isbn}), 409, "isbn_taken")
    assert api.post("/api/books", json={"title": "T", "authors": "A", "isbn": VALID_ISBN10}).status_code == 201
    assert_error(api.post("/api/books", json={"title": "T2", "authors": "A", "isbn": VALID_ISBN13_OF_IT}),
                 409, "isbn_taken")


# ---------------------------------------------------------------- edit and delete

def test_imported_books_cannot_be_edited_or_deleted(api, sql):
    before = sql.execute("SELECT * FROM books WHERE book_id = 2").fetchone()
    for payload in ({"title": "Changed"}, {"publication_year": 1999}, {"isbn": VALID_ISBN10}):
        assert_error(api.patch("/api/books/2", json=payload), 409, "imported_book_locked")
    assert_error(api.delete("/api/books/2"), 409, "imported_book_locked")
    assert sql.execute("SELECT * FROM books WHERE book_id = 2").fetchone() == before


def test_manual_book_edits_before_any_loan(api):
    b = api.post("/api/books", json={"title": "Draft", "authors": "A"}).json()
    r = api.patch("/api/books/{}".format(b["book_id"]),
                  json={"title": "Final", "authors": "B. Author", "isbn": VALID_ISBN10, "publication_year": -44})
    assert r.status_code == 200
    u = r.json()
    assert (u["title"], u["authors"], u["isbn_13"], u["publication_year"]) == ("Final", "B. Author", VALID_ISBN13_OF_IT, -44)
    cleared = api.patch("/api/books/{}".format(b["book_id"]), json={"isbn": None, "publication_year": None}).json()
    assert (cleared["isbn_10"], cleared["isbn_13"], cleared["publication_year"]) == (None, None, None)
    assert_error(api.patch("/api/books/{}".format(b["book_id"]), json={"isbn": "0439023483"}), 409, "isbn_taken")


def test_edit_requests_are_validated(api):
    b = api.post("/api/books", json={"title": "T", "authors": "A"}).json()
    path = "/api/books/{}".format(b["book_id"])
    for payload in ({}, {"title": None}, {"authors": None}, {"source": "csv"}, {"isbn": "123"}, {"publication_year": 0}):
        assert_error(api.patch(path, json=payload), 422, "validation_error")
    assert_error(api.patch("/api/books/999999", json={"title": "X"}), 404, "not_found")


def test_lent_manual_book_keeps_its_identity_and_history(api):
    b = api.post("/api/books", json={"title": "Lent Book", "authors": "A", "isbn": VALID_ISBN10}).json()
    path = "/api/books/{}".format(b["book_id"])
    loan = api.post("/api/loans", json={"book_id": b["book_id"], "member_id": 6}).json()
    api.post("/api/loans/{}/return".format(loan["loan_id"]))

    detail = api.get(path).json()
    assert (detail["has_loan_history"], detail["editable_fields"], detail["deletable"]) == (True, ["publication_year"], False)
    for payload in ({"title": "Renamed"}, {"authors": "Someone Else"}, {"isbn": None}):
        assert_error(api.patch(path, json=payload), 409, "book_identity_locked")
    assert api.patch(path, json={"publication_year": 2001}).json()["publication_year"] == 2001
    assert_error(api.delete(path), 409, "book_has_loan_history")
    # The historical loan still reads with the original title.
    assert api.get("/api/loans/{}".format(loan["loan_id"])).json()["book"]["title"] == "Lent Book"


def test_delete_manual_book_never_lent(api, sql):
    b = api.post("/api/books", json={"title": "Temporary", "authors": "A"}).json()
    r = api.delete("/api/books/{}".format(b["book_id"]))
    assert r.status_code == 204 and r.content == b""
    assert_error(api.get("/api/books/{}".format(b["book_id"])), 404, "not_found")
    assert sql.execute("SELECT count(*) FROM book_copies WHERE book_id = %s", (b["book_id"],)).fetchone()[0] == 0
    assert_error(api.delete("/api/books/999999"), 404, "not_found")


def test_dates_in_responses_are_iso(api, seed_date):
    loan = api.post("/api/loans", json={"book_id": 500, "member_id": 6}).json()
    assert loan["checked_out_on"] == seed_date.isoformat()
    date.fromisoformat(loan["due_on"])
