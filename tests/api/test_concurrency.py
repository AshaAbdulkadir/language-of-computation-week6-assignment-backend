"""T15: concurrent checkouts can neither assign one copy twice nor exceed the 5-loan limit.

Requests run in parallel threads through one TestClient: FastAPI runs each
synchronous endpoint in its own worker thread with its own pooled connection,
so the requests really do reach PostgreSQL at the same time. Two further tests
hold a lock open on a separate connection, which proves the locking order
deterministically rather than by chance.
"""

import threading
import time
from collections import Counter

import psycopg

from tests.api.helpers import assert_error


def run_in_parallel(api, payloads):
    barrier = threading.Barrier(len(payloads))
    results = [None] * len(payloads)

    def worker(i, payload):
        barrier.wait()
        results[i] = api.post("/api/loans", json=payload)

    threads = [threading.Thread(target=worker, args=(i, p)) for i, p in enumerate(payloads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return results


def outcome(response):
    return response.status_code if response.status_code == 201 else response.json()["error"]["code"]


def make_members(sql, n, prefix):
    return [sql.execute("INSERT INTO members (first_name, last_name, email) VALUES ('Race', %s, %s) RETURNING member_id",
                        (str(i), "{}{}@example.edu".format(prefix, i))).fetchone()[0] for i in range(n)]


def test_twenty_members_race_for_one_copy(api, sql):
    members = make_members(sql, 20, "race")
    results = run_in_parallel(api, [{"book_id": 700, "member_id": m} for m in members])
    tally = Counter(outcome(r) for r in results)
    assert tally == {201: 1, "no_copy_available": 19}, tally
    copy_id = sql.execute("SELECT copy_id FROM book_copies WHERE book_id = 700").fetchone()[0]
    assert sql.execute("SELECT count(*) FROM loans WHERE copy_id = %s AND returned_on IS NULL", (copy_id,)).fetchone()[0] == 1


def test_one_member_races_for_twelve_books(api, sql):
    member = make_members(sql, 1, "greedy")[0]
    results = run_in_parallel(api, [{"book_id": 800 + i, "member_id": member} for i in range(12)])
    tally = Counter(outcome(r) for r in results)
    assert tally == {201: 5, "loan_limit_reached": 7}, tally
    assert sql.execute("SELECT count(*) FROM loans WHERE member_id = %s AND returned_on IS NULL", (member,)).fetchone()[0] == 5


def test_locked_copy_is_skipped_not_double_assigned(api, fresh_db_url):
    # Another transaction holds the only copy of book 900, as an in-flight checkout would.
    with psycopg.connect(fresh_db_url) as other:
        other.execute("SELECT copy_id FROM book_copies WHERE book_id = 900 FOR UPDATE")
        started = time.monotonic()
        assert_error(api.post("/api/loans", json={"book_id": 900, "member_id": 6}), 409, "no_copy_available")
        assert time.monotonic() - started < 2.5          # SKIP LOCKED: no waiting
        other.rollback()                                 # the other checkout gave up
    assert api.post("/api/loans", json={"book_id": 900, "member_id": 6}).status_code == 201


def test_member_lock_serializes_checkouts_for_the_limit(api, sql, fresh_db_url):
    member = make_members(sql, 1, "edge")[0]
    for book in (910, 911, 912, 913):
        assert api.post("/api/loans", json={"book_id": book, "member_id": member}).status_code == 201

    # A concurrent checkout of a 5th book is in progress and holds the member lock.
    with psycopg.connect(fresh_db_url) as other:
        other.execute("SELECT 1 FROM members WHERE member_id = %s FOR UPDATE", (member,))
        copy_id = other.execute("SELECT copy_id FROM book_copies WHERE book_id = 914").fetchone()[0]
        other.execute("INSERT INTO loans (copy_id, member_id, checked_out_on, due_on) "
                      "VALUES (%s, %s, current_date, current_date + 14)", (copy_id, member))

        result = {}
        thread = threading.Thread(target=lambda: result.update(
            r=api.post("/api/loans", json={"book_id": 915, "member_id": member})))
        thread.start()
        time.sleep(1.0)
        assert thread.is_alive(), "the API checkout should wait for the member lock"
        other.commit()                                   # the 5th loan is now real
    thread.join(timeout=30)
    assert_error(result["r"], 409, "loan_limit_reached")
    assert sql.execute("SELECT count(*) FROM loans WHERE member_id = %s AND returned_on IS NULL", (member,)).fetchone()[0] == 5
