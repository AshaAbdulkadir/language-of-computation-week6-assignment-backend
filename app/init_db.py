"""Automatic, repeatable, idempotent database initialization (D13, BR-17).

On every start:
  1. Take a transaction-scoped advisory lock, so two starting processes can
     never initialize at the same time.
  2. Apply schema.sql (every statement is IF NOT EXISTS).
  3. If app_meta already records initialized_at, stop: nothing is inserted,
     updated, or deleted, so user changes survive every restart.
  4. Otherwise, in the same transaction: verify books.csv, run the unchanged
     Module 4 engine in temporary SQLite staging, copy the 10,000 books and
     the run log into PostgreSQL, create one synthetic copy per imported book,
     seed demonstration data, and record the markers.

Any failure rolls the whole transaction back, so a later start retries cleanly.
"""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from app import clock, seed
from app.ingestion import loader

SCHEMA_VERSION = "1"
SEED_VERSION = "1"
SCHEMA_SQL = (Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8")

# Arbitrary constant identifying this application's initialization lock.
INIT_LOCK_KEY = 620261209

EXPECTED_IMPORT = {"read": 10000, "loaded": 10000, "updated": 0, "skipped": 0, "rejected": 0}


class InitializationError(RuntimeError):
    pass


def _meta(conn):
    return dict(conn.execute("SELECT key, value FROM app_meta").fetchall())


def initialize(database_url, timezone_name, seed_demo_data=True, log=print):
    with psycopg.connect(database_url, connect_timeout=10) as conn:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (INIT_LOCK_KEY,))
            conn.execute(SCHEMA_SQL)
            meta = _meta(conn)

            if "initialized_at" in meta:
                if meta.get("schema_version") != SCHEMA_VERSION:
                    raise InitializationError(
                        "The database has schema version {} but this code expects {}. "
                        "Use a fresh database volume (see the README).".format(
                            meta.get("schema_version"), SCHEMA_VERSION))
                log("Database already initialized at {}; no data was changed.".format(meta["initialized_at"]))
                return {"action": "already_initialized", "initialized_at": meta["initialized_at"]}

            existing = conn.execute("SELECT count(*) FROM books").fetchone()[0]
            if existing:
                raise InitializationError(
                    "books already has {} rows but no initialization marker; refusing to load "
                    "data over it.".format(existing))

            actual_sha = loader.file_sha256(loader.BOOKS_CSV)
            if actual_sha != loader.BOOKS_CSV_SHA256:
                raise InitializationError("books.csv does not match the original dataset (SHA-256 {}).".format(actual_sha))

            log("Initializing: running the Module 4 ingestion engine in SQLite staging...")
            with tempfile.TemporaryDirectory(prefix="module4-staging-") as workdir:
                staging = loader.run_staging(loader.BOOKS_CSV, workdir)
            counts = staging.log_entry["counts"]
            unexpected = {k: counts.get(k) for k, v in EXPECTED_IMPORT.items() if counts.get(k) != v}
            if unexpected:
                raise InitializationError("Unexpected staging counts: {}".format(unexpected))

            books = loader.copy_books_to_postgres(conn, staging)
            loader.record_ingestion_run(conn, staging, loader.BOOKS_CSV.name)
            copies = conn.execute(
                """
                INSERT INTO book_copies (book_id, acquired_on, is_synthetic)
                SELECT book_id, NULL, true FROM books WHERE source = 'csv' ORDER BY book_id
                """
            ).rowcount

            seed_date = clock.today(timezone_name)
            seeded = {"members": 0, "loans": 0}
            if seed_demo_data:
                seeded = seed.seed_demo_data(conn, seed_date)

            initialized_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            markers = {"schema_version": SCHEMA_VERSION, "initialized_at": initialized_at}
            if seed_demo_data:
                markers.update({"seed_version": SEED_VERSION, "seed_date": seed_date.isoformat()})
            for key, value in markers.items():
                conn.execute("INSERT INTO app_meta (key, value) VALUES (%s, %s)", (key, value))

    summary = {
        "action": "initialized",
        "initialized_at": initialized_at,
        "books": books,
        "copies": copies,
        "warnings": counts["warnings"],
        "review": counts["review"],
        "members": seeded["members"],
        "loans": seeded["loans"],
    }
    log("Initialized: {}".format(summary))
    return summary
