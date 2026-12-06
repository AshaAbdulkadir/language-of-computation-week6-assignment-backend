"""Run the unchanged Module 4 engine in temporary SQLite staging, then copy
its accepted books and its run log into PostgreSQL (decision A1).

module4/ingest.py is never edited. It keeps books.db and ingestion-log.json in
module-level DB_PATH and LOG_PATH, which it reads at run time; the loader
points them at a staging folder, exactly as the Module 4 tests do (R40).
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sqlite3
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from psycopg.types.json import Json

MODULE4_DIR = Path(__file__).resolve().parents[2] / "module4"
BOOKS_CSV = MODULE4_DIR / "books.csv"

# SHA-256 of the original goodbooks-10k books.csv (verified against the
# upstream file and Module 4 commit 57ff921). Only this file is loaded (D4).
BOOKS_CSV_SHA256 = "4d21d0e0433128657c752e3a3d0405ac0ec11675d6c70c64cb0abf4ab1acb76a"

STAGING_DB_NAME = "staging-books.db"
STAGING_LOG_NAME = "staging-ingestion-log.json"


class StagingError(RuntimeError):
    pass


@dataclass
class StagingResult:
    columns: list        # column names of the staging books table, in order
    rows: list           # one dict per accepted book, ordered by book_id
    log_entry: dict      # the run record the engine appended for this run
    log_path: str
    db_path: str


def load_module4_engine():
    """Import module4/ingest.py under a private name, without modifying it."""
    spec = importlib.util.spec_from_file_location("module4_ingest", MODULE4_DIR / "ingest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_staging(csv_path, workdir):
    """Run the Module 4 engine once on csv_path, with its database and log in workdir.

    Calling it again with the same workdir is a repeat delivery, which the
    engine itself must classify as skipped (rules.md R23, R39).
    """
    engine = load_module4_engine()
    engine.DB_PATH = os.path.join(workdir, STAGING_DB_NAME)
    engine.LOG_PATH = os.path.join(workdir, STAGING_LOG_NAME)

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        exit_code = engine.main(["ingest.py", str(csv_path)])
    if exit_code != 0:
        raise StagingError("Module 4 ingestion failed (exit {}): {}".format(exit_code, err.getvalue().strip()))

    with open(engine.LOG_PATH, encoding="utf-8") as f:
        runs = json.load(f)
    entry = runs[-1]
    if entry.get("status") != "completed":
        raise StagingError("Module 4 run did not complete: {}".format(entry.get("failure_reason")))

    conn = sqlite3.connect("file:{}?mode=ro".format(engine.DB_PATH), uri=True)
    try:
        columns = [r[1] for r in conn.execute("PRAGMA table_info(books)")]
        if columns != engine.schema_columns():
            raise StagingError("Unexpected staging columns: {}".format(columns))
        cursor = conn.execute("SELECT * FROM books ORDER BY book_id")
        rows = [dict(zip(columns, values)) for values in cursor]
    finally:
        conn.close()
    return StagingResult(columns=columns, rows=rows, log_entry=entry,
                         log_path=engine.LOG_PATH, db_path=engine.DB_PATH)


def parse_publication_year(raw):
    """Derive an integer year from the supplier text, without changing the text.

    "2008.0" -> 2008, "-720.0" -> -720 (BCE). Blank, non-numeric, fractional,
    or out-of-range values give None (unknown).
    """
    if raw is None:
        return None
    try:
        value = Decimal(raw.strip())
    except InvalidOperation:
        return None
    if not value.is_finite() or value != value.to_integral_value():
        return None
    year = int(value)
    return year if -5000 <= year <= 2100 else None


def copy_books_to_postgres(conn, staging):
    """Insert every staged book into PostgreSQL with source 'csv'. Values are
    copied unchanged; publication_year is the only added (derived) value."""
    target_columns = staging.columns + ["source", "publication_year"]
    column_list = ", ".join('"{}"'.format(c) for c in target_columns)
    with conn.cursor() as cur:
        with cur.copy("COPY books ({}) FROM STDIN".format(column_list)) as copy:
            for row in staging.rows:
                values = [row[c] for c in staging.columns]
                values += ["csv", parse_publication_year(row["original_publication_year"])]
                copy.write_row(values)
    return len(staging.rows)


def record_ingestion_run(conn, staging, file_name):
    entry = staging.log_entry
    counts = entry["counts"]
    conn.execute(
        """
        INSERT INTO ingestion_runs
            (file_name, sha256, status, rows_read, loaded, updated, skipped, rejected,
             warnings, review, log_entry)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (file_name, entry["sha256"], entry["status"], counts["read"], counts["loaded"],
         counts["updated"], counts["skipped"], counts["rejected"], counts["warnings"],
         counts["review"], Json(entry)),
    )
