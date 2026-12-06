"""Dashboard statistics, computed from PostgreSQL in one statement (one snapshot)."""

from app.services.loans import date_params

DASHBOARD_SQL = """
WITH open_loans AS (
    SELECT copy_id FROM loans WHERE returned_on IS NULL
), loan_status AS (
    SELECT CASE WHEN l.returned_on IS NOT NULL THEN 'returned'
                WHEN l.due_on < %(today)s THEN 'overdue'
                WHEN l.due_on <= %(soon)s THEN 'due_soon'
                ELSE 'on_loan' END AS status
    FROM loans l
)
SELECT
    (SELECT count(*) FROM books) AS titles,
    (SELECT count(*) FROM book_copies) AS copies,
    (SELECT count(*) FROM book_copies c WHERE NOT EXISTS (SELECT 1 FROM open_loans o WHERE o.copy_id = c.copy_id)) AS available_copies,
    (SELECT count(*) FROM members) AS members_total,
    (SELECT count(*) FROM members WHERE status = 'active') AS members_active,
    (SELECT count(*) FROM members WHERE status = 'suspended') AS members_suspended,
    (SELECT count(*) FROM loan_status) AS loans_all,
    (SELECT count(*) FROM loan_status WHERE status <> 'returned') AS loans_active,
    (SELECT count(*) FROM loan_status WHERE status = 'on_loan') AS loans_on_loan,
    (SELECT count(*) FROM loan_status WHERE status = 'due_soon') AS loans_due_soon,
    (SELECT count(*) FROM loan_status WHERE status = 'overdue') AS loans_overdue,
    (SELECT count(*) FROM loan_status WHERE status = 'returned') AS loans_returned
"""


def dashboard(conn, today):
    r = conn.execute(DASHBOARD_SQL, date_params(today)).fetchone()
    return {
        "as_of": today,
        "books": {"titles": r["titles"], "copies": r["copies"], "available_copies": r["available_copies"]},
        "members": {"total": r["members_total"], "active": r["members_active"], "suspended": r["members_suspended"]},
        "loans": {"all": r["loans_all"], "active": r["loans_active"], "on_loan": r["loans_on_loan"],
                  "due_soon": r["loans_due_soon"], "overdue": r["loans_overdue"], "returned": r["loans_returned"]},
    }


def ingestion_runs(conn):
    return conn.execute(
        """
        SELECT run_id, recorded_at, file_name, sha256, status, rows_read, loaded, updated,
               skipped, rejected, warnings, review
        FROM ingestion_runs ORDER BY run_id
        """).fetchall()
