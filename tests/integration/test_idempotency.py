"""T06, T07, T08: repeat initialization and repeat ingestion change nothing."""

import psycopg

from app.ingestion.loader import BOOKS_CSV, run_staging
from app.init_db import initialize
from tests.conftest import FINGERPRINT_SQL, TIMEZONE, silent


def test_reinitialization_creates_no_duplicates(test_db_url, db, init_summary):
    before = db.execute(FINGERPRINT_SQL).fetchone()
    result = initialize(test_db_url, TIMEZONE, seed_demo_data=True, log=silent)
    assert result == {"action": "already_initialized", "initialized_at": init_summary["initialized_at"]}
    assert db.execute(FINGERPRINT_SQL).fetchone() == before
    assert db.execute("SELECT count(*) FROM ingestion_runs").fetchone()[0] == 1


def test_application_changes_survive_reinitialization(disposable_db):
    url = disposable_db("reinit")
    initialize(url, TIMEZONE, seed_demo_data=True, log=silent)
    with psycopg.connect(url, autocommit=True) as conn:
        member_id = conn.execute(
            "INSERT INTO members (first_name, last_name, email) VALUES ('Test', 'Person', 'test.person@example.edu') "
            "RETURNING member_id").fetchone()[0]
        loan_id = conn.execute(
            "UPDATE loans SET returned_on = checked_out_on + 1 WHERE loan_id = "
            "(SELECT min(loan_id) FROM loans WHERE returned_on IS NULL) RETURNING loan_id").fetchone()[0]
        book_id = conn.execute(
            "INSERT INTO books (source, title, authors) VALUES ('manual', 'A Manual Book', 'A. Writer') "
            "RETURNING book_id").fetchone()[0]
        conn.execute("UPDATE members SET status = 'suspended' WHERE email = 'avery.brooks@example.edu'")
        before = conn.execute(FINGERPRINT_SQL).fetchone()

    assert initialize(url, TIMEZONE, seed_demo_data=True, log=silent)["action"] == "already_initialized"

    with psycopg.connect(url, autocommit=True) as conn:
        assert conn.execute(FINGERPRINT_SQL).fetchone() == before
        assert conn.execute("SELECT count(*) FROM members WHERE member_id = %s", (member_id,)).fetchone()[0] == 1
        assert conn.execute("SELECT returned_on IS NOT NULL FROM loans WHERE loan_id = %s", (loan_id,)).fetchone()[0]
        assert conn.execute("SELECT title FROM books WHERE book_id = %s", (book_id,)).fetchone()[0] == "A Manual Book"
        assert book_id >= 1000000      # manual books never collide with supplier IDs
        assert conn.execute("SELECT status FROM members WHERE email = 'avery.brooks@example.edu'").fetchone()[0] == "suspended"
        assert conn.execute("SELECT count(*) FROM books WHERE source = 'csv'").fetchone()[0] == 10000


def test_module4_engine_repeat_delivery_is_skipped(tmp_path):
    first = run_staging(BOOKS_CSV, str(tmp_path))
    second = run_staging(BOOKS_CSV, str(tmp_path))
    c1, c2 = first.log_entry["counts"], second.log_entry["counts"]
    assert (c1["loaded"], c1["warnings"], c1["review"]) == (10000, 763, 11)
    assert (c2["read"], c2["loaded"], c2["updated"], c2["skipped"], c2["rejected"]) == (10000, 0, 0, 10000, 0)
    assert second.rows == first.rows
