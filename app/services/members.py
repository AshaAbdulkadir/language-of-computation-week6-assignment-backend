"""Members: list, search, detail, registration, edits, and removal (D6, A3, BR-06 to BR-08)."""

from psycopg import errors

from app.errors import conflict, not_found
from app.services.query import order_by, page_envelope, page_window, word_conditions

SORTS = {
    "last_name": "lower(last_name) {d}, lower(first_name) {d}, member_id {d}",
    "first_name": "lower(first_name) {d}, lower(last_name) {d}, member_id {d}",
    "email": "email {d}, member_id {d}",
    "member_since": "member_since {d}, member_id {d}",
    "member_id": "member_id {d}",
}

# Loan counts are computed from loans on every request (D17).
LISTING_CTE = """
WITH loan_counts AS (
    SELECT member_id,
           count(*) AS loan_history,
           count(*) FILTER (WHERE returned_on IS NULL) AS active_loans,
           count(*) FILTER (WHERE returned_on IS NULL AND due_on < %(today)s) AS overdue_loans
    FROM loans GROUP BY member_id
), listing AS (
    SELECT m.member_id, m.first_name, m.last_name, m.first_name || ' ' || m.last_name AS full_name,
           m.email, m.phone, m.member_since, m.status,
           coalesce(lc.active_loans, 0) AS active_loans,
           coalesce(lc.overdue_loans, 0) AS overdue_loans,
           coalesce(lc.loan_history, 0) AS loan_history
    FROM members m LEFT JOIN loan_counts lc ON lc.member_id = m.member_id
    WHERE {where}
)
"""


def list_members(conn, q, status, sort, order, page, page_size, today):
    params = {"today": today}
    where = word_conditions(q, ["m.first_name", "m.last_name", "m.email"], params, "q")
    if status:
        params["status"] = status
        where.append("m.status = %(status)s")
    cte = LISTING_CTE.format(where=" AND ".join(where) or "TRUE")
    total = conn.execute(cte + "SELECT count(*) AS n FROM listing", params).fetchone()["n"]
    page_window(page, page_size, params)
    rows = conn.execute(cte + "SELECT * FROM listing ORDER BY {} LIMIT %(limit)s OFFSET %(offset)s".format(
        order_by(SORTS, sort, order)), params).fetchall()
    return {**page_envelope(rows, page, page_size, total), "as_of": today}


def get_member(conn, member_id, today):
    row = conn.execute(LISTING_CTE.format(where="m.member_id = %(member_id)s") + "SELECT * FROM listing",
                       {"member_id": member_id, "today": today}).fetchone()
    if row is None:
        raise not_found("Member", member_id)
    history = row.pop("loan_history") > 0
    return {**row, "has_loan_history": history, "deletable": not history}


def _email_taken(conn, email, exclude_member_id=None):
    row = conn.execute("SELECT member_id FROM members WHERE email = %s AND member_id IS DISTINCT FROM %s",
                       (email, exclude_member_id)).fetchone()
    if row:
        raise conflict("email_taken", "Another member already uses this email address.")


def create_member(conn, body, today):
    _email_taken(conn, body.email)
    try:
        member_id = conn.execute(
            """
            INSERT INTO members (first_name, last_name, email, phone, member_since)
            VALUES (%s, %s, %s, %s, %s) RETURNING member_id
            """, (body.first_name, body.last_name, body.email, body.phone, today)).fetchone()["member_id"]
    except errors.UniqueViolation:   # a concurrent registration took the email first
        raise conflict("email_taken", "Another member already uses this email address.")
    return get_member(conn, member_id, today)


def update_member(conn, member_id, body, today):
    if conn.execute("SELECT 1 FROM members WHERE member_id = %s FOR UPDATE", (member_id,)).fetchone() is None:
        raise not_found("Member", member_id)
    changes = {name: getattr(body, name) for name in body.model_fields_set}
    if "email" in changes:
        _email_taken(conn, changes["email"], exclude_member_id=member_id)
    assignments = ", ".join("{0} = %({0})s".format(col) for col in sorted(changes))  # fixed model field names
    try:
        conn.execute("UPDATE members SET {}, updated_at = now() WHERE member_id = %(member_id)s".format(assignments),
                     {**changes, "member_id": member_id})
    except errors.UniqueViolation:
        raise conflict("email_taken", "Another member already uses this email address.")
    return get_member(conn, member_id, today)


def delete_member(conn, member_id):
    # Locking the member row serializes this with any checkout for the same member.
    if conn.execute("SELECT 1 FROM members WHERE member_id = %s FOR UPDATE", (member_id,)).fetchone() is None:
        raise not_found("Member", member_id)
    if conn.execute("SELECT 1 FROM loans WHERE member_id = %s LIMIT 1", (member_id,)).fetchone():
        raise conflict("member_has_loan_history",
                       "This member has borrowed books, so the record is kept. Set status to suspended instead.")
    try:
        conn.execute("DELETE FROM members WHERE member_id = %s", (member_id,))
    except errors.ForeignKeyViolation:
        raise conflict("member_has_loan_history",
                       "This member has borrowed books, so the record is kept. Set status to suspended instead.")
