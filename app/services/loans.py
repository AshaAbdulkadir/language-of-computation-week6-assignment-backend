"""Loans: list with complete status counts, detail, checkout, and return (BR-09 to BR-14).

Checkout concurrency (Step 2 design, section 3):
  1. Lock the member row (FOR UPDATE). Two checkouts for the same member run
     one after the other, so the 5-loan count is always exact.
  2. Claim one free copy with FOR UPDATE SKIP LOCKED. Two checkouts of the last
     copy cannot both get it.
  3. The partial unique index loans_one_open_loan_per_copy is the final backstop.
Locks are always taken member first, then copy, so checkouts cannot deadlock.
"""

from datetime import timedelta

from psycopg import errors

from app.errors import conflict, not_found
from app.rules import DUE_SOON_DAYS, LOAN_PERIOD_DAYS, MAX_ACTIVE_LOANS
from app.services.query import order_by, page_envelope, page_window, word_conditions

SORTS = {
    "due_on": "due_on {d}, loan_id {d}",
    "checked_out_on": "checked_out_on {d}, loan_id {d}",
    "returned_on": "returned_on {d} NULLS LAST, loan_id {d}",
    "loan_id": "loan_id {d}",
}

# BR-13. Status is computed, never stored: returned, then overdue (due before
# today), then due_soon (due today through today + 3), otherwise on_loan.
STATUS_SQL = """
CASE WHEN l.returned_on IS NOT NULL THEN 'returned'
     WHEN l.due_on < %(today)s THEN 'overdue'
     WHEN l.due_on <= %(soon)s THEN 'due_soon'
     ELSE 'on_loan' END
"""

LISTING_CTE = """
WITH listing AS (
    SELECT l.loan_id, l.copy_id, l.checked_out_on, l.due_on, l.returned_on,
           {status} AS status,
           CASE WHEN l.returned_on IS NULL AND l.due_on < %(today)s THEN %(today)s - l.due_on ELSE 0 END AS days_overdue,
           b.book_id, b.title, b.authors,
           m.member_id, m.first_name || ' ' || m.last_name AS full_name, m.email
    FROM loans l
    JOIN book_copies c ON c.copy_id = l.copy_id
    JOIN books b ON b.book_id = c.book_id
    JOIN members m ON m.member_id = l.member_id
    WHERE {where}
)
""".replace("{status}", STATUS_SQL)

COUNTS_SQL = """
SELECT count(*) AS "all",
       count(*) FILTER (WHERE status <> 'returned') AS active,
       count(*) FILTER (WHERE status = 'on_loan') AS on_loan,
       count(*) FILTER (WHERE status = 'due_soon') AS due_soon,
       count(*) FILTER (WHERE status = 'overdue') AS overdue,
       count(*) FILTER (WHERE status = 'returned') AS returned
FROM listing
"""


def date_params(today):
    return {"today": today, "soon": today + timedelta(days=DUE_SOON_DAYS)}


def _shape(row):
    return {
        "loan_id": row["loan_id"], "status": row["status"], "checked_out_on": row["checked_out_on"],
        "due_on": row["due_on"], "returned_on": row["returned_on"], "days_overdue": row["days_overdue"],
        "copy_id": row["copy_id"],
        "book": {"book_id": row["book_id"], "title": row["title"], "authors": row["authors"]},
        "member": {"member_id": row["member_id"], "full_name": row["full_name"], "email": row["email"]},
    }


def list_loans(conn, status, q, member_id, book_id, sort, order, page, page_size, today):
    params = date_params(today)
    where = word_conditions(q, ["b.title", "b.authors", "m.first_name", "m.last_name", "m.email"], params, "q")
    if member_id is not None:
        params["member_id"] = member_id
        where.append("l.member_id = %(member_id)s")
    if book_id is not None:
        params["book_id"] = book_id
        where.append("c.book_id = %(book_id)s")
    cte = LISTING_CTE.format(where=" AND ".join(where) or "TRUE")

    # Tab counts ignore the status filter and pagination (B6); same snapshot as the page.
    counts = conn.execute(cte + COUNTS_SQL, params).fetchone()
    if status == "all":
        status_clause = "TRUE"
    elif status == "active":
        status_clause = "status <> 'returned'"
    else:
        params["status"] = status
        status_clause = "status = %(status)s"
    total = conn.execute(cte + "SELECT count(*) AS n FROM listing WHERE " + status_clause, params).fetchone()["n"]
    page_window(page, page_size, params)
    rows = conn.execute(cte + "SELECT * FROM listing WHERE {} ORDER BY {} LIMIT %(limit)s OFFSET %(offset)s".format(
        status_clause, order_by(SORTS, sort, order)), params).fetchall()
    return {**page_envelope([_shape(r) for r in rows], page, page_size, total), "as_of": today, "counts": counts}


def get_loan(conn, loan_id, today):
    row = conn.execute(LISTING_CTE.format(where="l.loan_id = %(loan_id)s") + "SELECT * FROM listing",
                       {**date_params(today), "loan_id": loan_id}).fetchone()
    if row is None:
        raise not_found("Loan", loan_id)
    return _shape(row)


def checkout(conn, book_id, member_id, today):
    member = conn.execute("SELECT status FROM members WHERE member_id = %s FOR UPDATE", (member_id,)).fetchone()
    if member is None:
        raise not_found("Member", member_id)
    if conn.execute("SELECT 1 FROM books WHERE book_id = %s", (book_id,)).fetchone() is None:
        raise not_found("Book", book_id)
    if member["status"] != "active":
        raise conflict("member_not_active", "Suspended members cannot borrow books. They can still return them.")

    active = conn.execute("SELECT count(*) AS n FROM loans WHERE member_id = %s AND returned_on IS NULL",
                          (member_id,)).fetchone()["n"]
    if active >= MAX_ACTIVE_LOANS:
        raise conflict("loan_limit_reached", "Member {} already has {} unreturned loans, the maximum.".format(
            member_id, MAX_ACTIVE_LOANS))

    same_book = conn.execute(
        """
        SELECT 1 FROM loans l JOIN book_copies c ON c.copy_id = l.copy_id
        WHERE l.member_id = %s AND c.book_id = %s AND l.returned_on IS NULL
        """, (member_id, book_id)).fetchone()
    if same_book:
        raise conflict("already_borrowing_book", "This member already has a copy of this book.")

    copy = conn.execute(
        """
        SELECT c.copy_id FROM book_copies c
        WHERE c.book_id = %s
          AND NOT EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = c.copy_id AND l.returned_on IS NULL)
        ORDER BY c.copy_id
        LIMIT 1
        FOR UPDATE OF c SKIP LOCKED
        """, (book_id,)).fetchone()
    if copy is None:
        raise conflict("no_copy_available", "Every copy of this book is on loan.")

    try:
        loan_id = conn.execute(
            """
            INSERT INTO loans (copy_id, member_id, checked_out_on, due_on)
            VALUES (%s, %s, %s, %s) RETURNING loan_id
            """, (copy["copy_id"], member_id, today, today + timedelta(days=LOAN_PERIOD_DAYS))).fetchone()["loan_id"]
    except errors.UniqueViolation:   # backstop: the copy gained an open loan concurrently
        raise conflict("no_copy_available", "Every copy of this book is on loan.")
    return get_loan(conn, loan_id, today)


def return_loan(conn, loan_id, today):
    updated = conn.execute(
        "UPDATE loans SET returned_on = %s WHERE loan_id = %s AND returned_on IS NULL RETURNING loan_id",
        (today, loan_id)).fetchone()
    if updated is None:
        if conn.execute("SELECT 1 FROM loans WHERE loan_id = %s", (loan_id,)).fetchone() is None:
            raise not_found("Loan", loan_id)
        raise conflict("loan_already_returned", "This loan has already been returned.")
    return get_loan(conn, loan_id, today)
