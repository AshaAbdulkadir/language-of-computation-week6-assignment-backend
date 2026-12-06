"""T09: the database itself rejects invalid records.

Every statement runs in a transaction that is always rolled back, so the shared
test database is unchanged afterward.
"""

import pytest
from psycopg import errors

SEEDED_OPEN_COPY = "(SELECT copy_id FROM book_copies WHERE book_id = 1)"     # book 1 has an open seeded loan
FREE_COPY = "(SELECT copy_id FROM book_copies WHERE book_id = 500)"
A_MEMBER = "(SELECT member_id FROM members WHERE email = 'farah.haddad@example.edu')"
MEMBER_WITH_LOANS = "(SELECT member_id FROM members WHERE email = 'avery.brooks@example.edu')"

REJECTED = [
    ("second open loan on the same copy",
     "INSERT INTO loans (copy_id, member_id, checked_out_on, due_on) "
     "VALUES ({}, {}, current_date, current_date + 14)".format(SEEDED_OPEN_COPY, A_MEMBER),
     errors.UniqueViolation),
    ("due date not after checkout",
     "INSERT INTO loans (copy_id, member_id, checked_out_on, due_on) "
     "VALUES ({}, {}, current_date, current_date)".format(FREE_COPY, A_MEMBER),
     errors.CheckViolation),
    ("return before checkout",
     "INSERT INTO loans (copy_id, member_id, checked_out_on, due_on, returned_on) "
     "VALUES ({}, {}, current_date, current_date + 14, current_date - 1)".format(FREE_COPY, A_MEMBER),
     errors.CheckViolation),
    ("loan for a copy that does not exist",
     "INSERT INTO loans (copy_id, member_id, checked_out_on, due_on) VALUES (999999, {}, current_date, current_date + 14)".format(A_MEMBER),
     errors.ForeignKeyViolation),
    ("duplicate email (same case)",
     "INSERT INTO members (first_name, last_name, email) VALUES ('A', 'B', 'avery.brooks@example.edu')",
     errors.UniqueViolation),
    ("email not stored lowercased",
     "INSERT INTO members (first_name, last_name, email) VALUES ('A', 'B', 'AVERY.BROOKS@example.edu')",
     errors.CheckViolation),
    ("malformed email",
     "INSERT INTO members (first_name, last_name, email) VALUES ('A', 'B', 'not-an-email')",
     errors.CheckViolation),
    ("unknown member status",
     "INSERT INTO members (first_name, last_name, email, status) VALUES ('A', 'B', 'a.b@example.edu', 'inactive')",
     errors.CheckViolation),
    ("untrimmed member name",
     "INSERT INTO members (first_name, last_name, email) VALUES (' A', 'B', 'a.b@example.edu')",
     errors.CheckViolation),
    ("delete a member with loan history",
     "DELETE FROM members WHERE member_id = {}".format(MEMBER_WITH_LOANS),
     errors.ForeignKeyViolation),
    ("delete a book whose copy has loan history (cascade blocked)",
     "DELETE FROM books WHERE book_id = 1",
     errors.ForeignKeyViolation),
    ("blank title",
     "INSERT INTO books (source, title, authors) VALUES ('manual', '   ', 'A')",
     errors.CheckViolation),
    ("missing authors",
     "INSERT INTO books (source, title) VALUES ('manual', 'T')",
     errors.NotNullViolation),
    ("unknown book source",
     "INSERT INTO books (source, title, authors) VALUES ('import', 'T', 'A')",
     errors.CheckViolation),
    ("ISMN 9790 value as a cleaned ISBN-13",
     "INSERT INTO books (source, title, authors, isbn_13_clean) VALUES ('manual', 'T', 'A', '9790439139601')",
     errors.CheckViolation),
    ("malformed cleaned ISBN-10",
     "INSERT INTO books (source, title, authors, isbn_10_clean) VALUES ('manual', 'T', 'A', '04391396x0')",
     errors.CheckViolation),
    ("cleaned ISBN-13 already owned by another book",
     "INSERT INTO books (source, title, authors, isbn_13_clean) "
     "SELECT 'manual', 'T', 'A', isbn_13_clean FROM books WHERE book_id = 1",
     errors.UniqueViolation),
    ("goodreads id already owned by another book",
     "INSERT INTO books (source, title, authors, goodreads_id_clean) "
     "SELECT 'manual', 'T', 'A', goodreads_id_clean FROM books WHERE book_id = 1",
     errors.UniqueViolation),
    ("publication year out of range",
     "INSERT INTO books (source, title, authors, publication_year) VALUES ('manual', 'T', 'A', 3000)",
     errors.CheckViolation),
    ("ingestion outcomes that do not add up (R32)",
     "INSERT INTO ingestion_runs (file_name, sha256, status, rows_read, loaded, updated, skipped, rejected, log_entry) "
     "VALUES ('x.csv', 'unavailable', 'completed', 10, 1, 1, 1, 1, '{}')",
     errors.CheckViolation),
]


@pytest.mark.parametrize("statement, error", [(s, e) for _, s, e in REJECTED], ids=[n for n, _, _ in REJECTED])
def test_database_rejects(db, statement, error):
    with pytest.raises(error):
        with db.transaction(force_rollback=True):
            db.execute(statement)


def test_returned_copy_can_be_lent_again(db):
    with db.transaction(force_rollback=True):
        db.execute("UPDATE loans SET returned_on = checked_out_on + 1 WHERE copy_id = {} AND returned_on IS NULL".format(SEEDED_OPEN_COPY))
        db.execute("INSERT INTO loans (copy_id, member_id, checked_out_on, due_on) "
                   "VALUES ({}, {}, current_date, current_date + 14)".format(SEEDED_OPEN_COPY, A_MEMBER))


def test_book_without_loan_history_can_be_deleted_with_its_copies(db):
    with db.transaction(force_rollback=True):
        book_id = db.execute("INSERT INTO books (source, title, authors) VALUES ('manual', 'T', 'A') RETURNING book_id").fetchone()[0]
        db.execute("INSERT INTO book_copies (book_id, acquired_on) VALUES (%s, current_date)", (book_id,))
        db.execute("DELETE FROM books WHERE book_id = %s", (book_id,))
        assert db.execute("SELECT count(*) FROM book_copies WHERE book_id = %s", (book_id,)).fetchone()[0] == 0


def test_rollbacks_left_shared_data_unchanged(db):
    assert db.execute("SELECT count(*) FROM books").fetchone()[0] == 10000
    assert db.execute("SELECT count(*) FROM members").fetchone()[0] == 6
    assert db.execute("SELECT count(*) FROM loans").fetchone()[0] == 10
