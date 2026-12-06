"""Books: list, search, detail, and controlled create, edit, and delete (D6, A2, S2)."""

from psycopg import errors

from app.errors import conflict, invalid, not_found
from app.rules import MIN_MANUAL_YEAR
from app.services.isbn import InvalidIsbn, clean_manual_isbn
from app.services.query import isbn_candidate, order_by, page_envelope, page_window, word_conditions

SUPPLIER_FIELDS = [
    "goodreads_book_id", "best_book_id", "work_id", "books_count", "isbn", "isbn13", "authors",
    "original_publication_year", "original_title", "title", "language_code", "average_rating",
    "ratings_count", "work_ratings_count", "work_text_reviews_count", "ratings_1", "ratings_2",
    "ratings_3", "ratings_4", "ratings_5", "image_url", "small_image_url",
]
MANUAL_EDITABLE = ["title", "authors", "isbn", "publication_year"]
MANUAL_EDITABLE_AFTER_LOANS = ["publication_year"]     # S2: identity is fixed once lent

SORTS = {
    "title": "lower(title) {d}, book_id {d}",
    "authors": "lower(authors) {d}, book_id {d}",
    "publication_year": "publication_year {d} NULLS LAST, book_id {d}",
    "book_id": "book_id {d}",
}

# Copy counts come from the authoritative tables on every request (D17).
LISTING_CTE = """
WITH open_loans AS (
    SELECT copy_id FROM loans WHERE returned_on IS NULL
), copy_counts AS (
    SELECT c.book_id,
           count(*) AS total_copies,
           count(*) FILTER (WHERE o.copy_id IS NULL) AS available_copies
    FROM book_copies c LEFT JOIN open_loans o ON o.copy_id = c.copy_id
    GROUP BY c.book_id
), listing AS (
    SELECT b.book_id, b.source, b.title, b.authors,
           b.isbn_10_clean AS isbn_10, b.isbn_13_clean AS isbn_13,
           b.publication_year, b.language_code, b.average_rating, b.small_image_url,
           coalesce(cc.total_copies, 0) AS total_copies,
           coalesce(cc.available_copies, 0) AS available_copies
    FROM books b LEFT JOIN copy_counts cc ON cc.book_id = b.book_id
    WHERE {where}
)
"""

HISTORY_SQL = """
SELECT EXISTS (
    SELECT 1 FROM loans l JOIN book_copies c ON c.copy_id = l.copy_id WHERE c.book_id = %(book_id)s
) AS has_loan_history
"""


def list_books(conn, q, year, available, sort, order, page, page_size):
    params = {}
    where = word_conditions(q, ["b.title", "b.authors"], params, "q", year_column="b.publication_year",
                            isbn_columns=["b.isbn_10_clean", "b.isbn_13_clean"])
    whole = isbn_candidate(q)
    if whole and len(q.split()) > 1:     # an ISBN typed with spaces between its groups
        params["qisbn"] = whole
        where = ["((" + " AND ".join(where) + ") OR b.isbn_10_clean = %(qisbn)s OR b.isbn_13_clean = %(qisbn)s)"]
    if year is not None:
        params["year"] = year
        where.append("b.publication_year = %(year)s")
    outer = "TRUE"
    if available is not None:
        outer = "available_copies > 0" if available else "available_copies = 0"
    cte = LISTING_CTE.format(where=" AND ".join(where) or "TRUE")

    total = conn.execute(cte + "SELECT count(*) AS n FROM listing WHERE " + outer, params).fetchone()["n"]
    page_window(page, page_size, params)
    rows = conn.execute(
        cte + "SELECT * FROM listing WHERE {} ORDER BY {} LIMIT %(limit)s OFFSET %(offset)s".format(
            outer, order_by(SORTS, sort, order)), params).fetchall()
    return page_envelope(rows, page, page_size, total)


def _permissions(source, has_history):
    if source == "csv":
        return [], False
    if has_history:
        return list(MANUAL_EDITABLE_AFTER_LOANS), False
    return list(MANUAL_EDITABLE), True


def get_book(conn, book_id):
    row = conn.execute(LISTING_CTE.format(where="b.book_id = %(book_id)s") + "SELECT * FROM listing",
                       {"book_id": book_id}).fetchone()
    if row is None:
        raise not_found("Book", book_id)
    raw = conn.execute("SELECT {} FROM books WHERE book_id = %(book_id)s".format(", ".join(SUPPLIER_FIELDS)),
                       {"book_id": book_id}).fetchone()
    history = conn.execute(HISTORY_SQL, {"book_id": book_id}).fetchone()["has_loan_history"]
    editable, deletable = _permissions(row["source"], history)
    return {**row, "raw": dict(raw) if row["source"] == "csv" else None, "has_loan_history": history,
            "editable_fields": editable, "deletable": deletable}


def _validate_year(year, today):
    if year is None:
        return
    if year == 0:
        raise invalid("publication_year", "There is no year 0. Use -1 for 1 BCE and 1 for 1 CE.")
    if not MIN_MANUAL_YEAR <= year <= today.year:
        raise invalid("publication_year", "Must be between {} and {}.".format(MIN_MANUAL_YEAR, today.year))


def _clean_isbn(raw):
    if raw is None or raw == "":
        return None, None
    try:
        return clean_manual_isbn(raw)
    except InvalidIsbn as exc:
        raise invalid("isbn", str(exc))


def _ensure_isbn_free(conn, isbn_10, isbn_13, exclude_book_id=None):
    if not isbn_10 and not isbn_13:
        return
    owner = conn.execute(
        """
        SELECT book_id FROM books
        WHERE (isbn_10_clean = %(i10)s OR isbn_13_clean = %(i13)s)
          AND book_id IS DISTINCT FROM %(exclude)s
        ORDER BY book_id LIMIT 1
        """, {"i10": isbn_10, "i13": isbn_13, "exclude": exclude_book_id}).fetchone()
    if owner:
        raise conflict("isbn_taken", "This ISBN already belongs to book {}.".format(owner["book_id"]))


def _isbn_unique_violation(exc):
    name = getattr(exc.diag, "constraint_name", "") or ""
    return "isbn" in name


def create_book(conn, body, today):
    _validate_year(body.publication_year, today)
    isbn_10, isbn_13 = _clean_isbn(body.isbn)
    _ensure_isbn_free(conn, isbn_10, isbn_13)
    try:
        book_id = conn.execute(
            """
            INSERT INTO books (source, title, authors, isbn_10_clean, isbn_13_clean, publication_year)
            VALUES ('manual', %(title)s, %(authors)s, %(i10)s, %(i13)s, %(year)s)
            RETURNING book_id
            """, {"title": body.title, "authors": body.authors, "i10": isbn_10, "i13": isbn_13,
                  "year": body.publication_year}).fetchone()["book_id"]
    except errors.UniqueViolation as exc:   # a concurrent request took the ISBN first
        if _isbn_unique_violation(exc):
            raise conflict("isbn_taken", "This ISBN already belongs to another book.")
        raise
    conn.execute("INSERT INTO book_copies (book_id, acquired_on) VALUES (%s, %s)", (book_id, today))
    return get_book(conn, book_id)


def update_book(conn, book_id, body, today):
    book = conn.execute("SELECT book_id, source FROM books WHERE book_id = %s FOR UPDATE", (book_id,)).fetchone()
    if book is None:
        raise not_found("Book", book_id)
    history = conn.execute(HISTORY_SQL, {"book_id": book_id}).fetchone()["has_loan_history"]
    editable, _ = _permissions(book["source"], history)
    requested = sorted(body.model_fields_set)
    locked = [f for f in requested if f not in editable]
    if locked:
        if book["source"] == "csv":
            raise conflict("imported_book_locked",
                           "Imported books cannot be edited: their fields come from the goodbooks-10k dataset.")
        raise conflict("book_identity_locked",
                       "This book has loan history, so {} can no longer change; only publication_year can.".format(
                           ", ".join(locked)))

    changes = {}
    if "title" in body.model_fields_set:
        changes["title"] = body.title
    if "authors" in body.model_fields_set:
        changes["authors"] = body.authors
    if "publication_year" in body.model_fields_set:
        _validate_year(body.publication_year, today)
        changes["publication_year"] = body.publication_year
    if "isbn" in body.model_fields_set:
        isbn_10, isbn_13 = _clean_isbn(body.isbn)
        _ensure_isbn_free(conn, isbn_10, isbn_13, exclude_book_id=book_id)
        changes["isbn_10_clean"], changes["isbn_13_clean"] = isbn_10, isbn_13

    assignments = ", ".join("{0} = %({0})s".format(col) for col in changes)   # columns from the fixed list above
    try:
        conn.execute("UPDATE books SET {}, updated_at = now() WHERE book_id = %(book_id)s".format(assignments),
                     {**changes, "book_id": book_id})
    except errors.UniqueViolation as exc:
        if _isbn_unique_violation(exc):
            raise conflict("isbn_taken", "This ISBN already belongs to another book.")
        raise
    return get_book(conn, book_id)


def delete_book(conn, book_id):
    book = conn.execute("SELECT source FROM books WHERE book_id = %s FOR UPDATE", (book_id,)).fetchone()
    if book is None:
        raise not_found("Book", book_id)
    if book["source"] == "csv":
        raise conflict("imported_book_locked", "Imported books cannot be deleted.")
    if conn.execute(HISTORY_SQL, {"book_id": book_id}).fetchone()["has_loan_history"]:
        raise conflict("book_has_loan_history", "This book has been lent, so it is kept to preserve loan history.")
    try:
        conn.execute("DELETE FROM books WHERE book_id = %s", (book_id,))   # its copies are deleted with it
    except errors.ForeignKeyViolation:   # a checkout committed while this request waited
        raise conflict("book_has_loan_history", "This book has been lent, so it is kept to preserve loan history.")
