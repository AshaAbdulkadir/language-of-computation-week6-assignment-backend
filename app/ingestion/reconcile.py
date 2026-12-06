"""Field-by-field reconciliation of PostgreSQL books against the Module 4
SQLite staging output (correction 5: logical comparison, not file checksums).

Normalization between the two engines is explicit and limited to:
  * book_id: SQLite INTEGER and PostgreSQL integer, both compared as Python int.
  * goodreads_id_clean: SQLite INTEGER and PostgreSQL bigint, both as int or None.
  * Every other staging column: text or NULL in both, compared exactly
    (so an empty raw ISBN string must stay '' and must not become NULL).
PostgreSQL-only columns are checked separately: source must be 'csv', and
publication_year must equal the documented derivation of original_publication_year.

Usage (read-only): python -m app.ingestion.reconcile
"""

import json
import os
import sys
import tempfile

import psycopg

from app.ingestion.loader import BOOKS_CSV, parse_publication_year, run_staging

INTEGER_COLUMNS = {"book_id", "goodreads_id_clean"}


def _normalize(column, value):
    if value is None:
        return None
    if column in INTEGER_COLUMNS:
        return int(value)
    return value


def reconcile(conn, staging, max_examples=10):
    columns = staging.columns
    select_list = ", ".join('"{}"'.format(c) for c in columns + ["source", "publication_year"])
    pg_rows = {}
    with conn.cursor() as cur:
        cur.execute("SELECT {} FROM books WHERE source = 'csv' ORDER BY book_id".format(select_list))
        for values in cur:
            row = dict(zip(columns + ["source", "publication_year"], values))
            pg_rows[row["book_id"]] = row

    staged = {int(r["book_id"]): r for r in staging.rows}
    mismatches = []
    fields_compared = 0
    for book_id, srow in staged.items():
        prow = pg_rows.get(book_id)
        if prow is None:
            continue
        for column in columns:
            fields_compared += 1
            left, right = _normalize(column, srow[column]), _normalize(column, prow[column])
            if left != right or type(left) is not type(right):
                mismatches.append({"book_id": book_id, "column": column, "staging": left, "postgres": right})
        fields_compared += 2
        if prow["source"] != "csv":
            mismatches.append({"book_id": book_id, "column": "source", "staging": "csv", "postgres": prow["source"]})
        expected_year = parse_publication_year(srow["original_publication_year"])
        if prow["publication_year"] != expected_year:
            mismatches.append({"book_id": book_id, "column": "publication_year",
                               "staging": expected_year, "postgres": prow["publication_year"]})

    years = [r["publication_year"] for r in pg_rows.values()]
    return {
        "staging_rows": len(staged),
        "postgres_csv_rows": len(pg_rows),
        "missing_in_postgres": sorted(set(staged) - set(pg_rows))[:max_examples],
        "extra_in_postgres": sorted(set(pg_rows) - set(staged))[:max_examples],
        "columns_compared": len(columns) + 2,
        "fields_compared": fields_compared,
        "mismatch_count": len(mismatches),
        "mismatch_examples": mismatches[:max_examples],
        "negative_publication_years": sum(1 for y in years if y is not None and y < 0),
        "unknown_publication_years": sum(1 for y in years if y is None),
        "unknown_year_with_raw_text": sum(
            1 for r in pg_rows.values() if r["publication_year"] is None and r["original_publication_year"] is not None),
        "empty_raw_isbn": sum(1 for r in pg_rows.values() if r["isbn"] == ""),
        "empty_raw_isbn13": sum(1 for r in pg_rows.values() if r["isbn13"] == ""),
        "null_raw_isbn": sum(1 for r in pg_rows.values() if r["isbn"] is None),
        "null_raw_isbn13": sum(1 for r in pg_rows.values() if r["isbn13"] is None),
    }


def main():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as workdir:
        staging = run_staging(BOOKS_CSV, workdir)
        with psycopg.connect(database_url) as conn:
            conn.read_only = True
            report = reconcile(conn, staging)
    print(json.dumps(report, indent=2, default=str))
    return 0 if report["mismatch_count"] == 0 and report["staging_rows"] == report["postgres_csv_rows"] else 1


if __name__ == "__main__":
    sys.exit(main())
