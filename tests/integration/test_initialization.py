"""T03, T05, and seed coverage: what the first initialization produces."""

import json
from datetime import date, timedelta

from app.ingestion.export_log import fetch_runs, render

MODULE4_LOG_KEYS = ['run_date', 'run_time', 'status', 'file', 'file_path', 'sha256', 'counts',
                    'counts_by_issue', 'repairs', 'changes', 'attention']
RUN_TIME_KEYS = {"run_date", "run_time"}


def scalar(db, query, params=None):
    return db.execute(query, params).fetchone()[0]


def test_init_summary(init_summary):
    assert init_summary["action"] == "initialized"
    assert init_summary["books"] == 10000
    assert init_summary["copies"] == 10000
    assert (init_summary["warnings"], init_summary["review"]) == (763, 11)


def test_exactly_10000_imported_books(db):
    assert scalar(db, "SELECT count(*) FROM books") == 10000
    assert scalar(db, "SELECT count(*) FROM books WHERE source = 'csv'") == 10000
    assert db.execute("SELECT min(book_id), max(book_id) FROM books").fetchone() == (1, 10000)


def test_batch2_is_not_loaded(db):
    assert scalar(db, "SELECT count(*) FROM books WHERE book_id > 10000") == 0


def test_one_synthetic_copy_per_imported_book(db):
    assert scalar(db, "SELECT count(*) FROM book_copies") == 10000
    assert scalar(db, "SELECT count(*) FROM book_copies WHERE is_synthetic AND acquired_on IS NULL") == 10000
    assert scalar(db, "SELECT count(DISTINCT book_id) FROM book_copies") == 10000


def test_ingestion_run_recorded_with_counts(db):
    rows = db.execute(
        "SELECT file_name, status, rows_read, loaded, updated, skipped, rejected, warnings, review, sha256 "
        "FROM ingestion_runs").fetchall()
    assert rows == [("books.csv", "completed", 10000, 10000, 0, 0, 0, 763, 11,
                     "4d21d0e0433128657c752e3a3d0405ac0ec11675d6c70c64cb0abf4ab1acb76a")]


def test_log_entry_preserves_warnings_and_review_records(db, staging):
    stored = fetch_runs(db)
    assert len(stored) == 1
    entry = stored[0]
    assert list(entry.keys()) == MODULE4_LOG_KEYS          # json type keeps Module 4's key order
    assert entry["counts"]["warnings"] == 763
    assert entry["counts"]["review"] == 11
    assert sum(1 for record in entry["attention"] if record.get("review")) == 11
    # Identical to an independent run of the same engine on the same file,
    # apart from the moment the run happened.
    strip = lambda e: {k: v for k, v in e.items() if k not in RUN_TIME_KEYS}
    assert strip(entry) == strip(staging.log_entry)


def test_export_reproduces_module4_log_format(db, staging):
    # render() writes exactly what Module 4's append_log() writes for the same runs.
    with open(staging.log_path, encoding="utf-8") as f:
        module4_text = f.read()
    assert render(json.loads(module4_text)) == module4_text
    exported = json.loads(render(fetch_runs(db)))
    assert isinstance(exported, list) and len(exported) == 1


def test_markers_recorded(db, init_summary):
    meta = dict(db.execute("SELECT key, value FROM app_meta").fetchall())
    assert meta["schema_version"] == "1"
    assert meta["seed_version"] == "1"
    assert meta["initialized_at"] == init_summary["initialized_at"]
    date.fromisoformat(meta["seed_date"])


def test_seed_covers_approved_scenarios(db):
    seed_date = date.fromisoformat(scalar(db, "SELECT value FROM app_meta WHERE key = 'seed_date'"))
    open_due = [r[0] for r in db.execute("SELECT due_on FROM loans WHERE returned_on IS NULL")]
    for offset in (0, 3, 4, -1, -10):
        assert seed_date + timedelta(days=offset) in open_due
    assert scalar(db, "SELECT count(*) FROM members") == 6
    assert scalar(db, "SELECT count(*) FROM members WHERE status = 'suspended'") == 1
    assert scalar(db, "SELECT count(*) FROM members WHERE email NOT LIKE '%%@example.edu'") == 0
    assert scalar(db, "SELECT max(n) FROM (SELECT count(*) AS n FROM loans WHERE returned_on IS NULL GROUP BY member_id) t") == 5
    assert scalar(db, "SELECT count(*) FROM loans WHERE returned_on > due_on") == 1
    assert scalar(db, "SELECT count(*) FROM loans WHERE returned_on <= due_on") == 1
    assert scalar(db, "SELECT count(*) FROM members m WHERE NOT EXISTS (SELECT 1 FROM loans l WHERE l.member_id = m.member_id)") == 1
    assert scalar(db, "SELECT count(*) FROM loans WHERE due_on - checked_out_on <> 14") == 0
