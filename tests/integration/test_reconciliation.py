"""T04: PostgreSQL books reconcile field by field with the Module 4 staging output."""

from app.ingestion.reconcile import reconcile


def test_every_field_reconciles(db, staging):
    report = reconcile(db, staging)
    assert report["staging_rows"] == 10000
    assert report["postgres_csv_rows"] == 10000
    assert report["missing_in_postgres"] == [] and report["extra_in_postgres"] == []
    assert report["columns_compared"] == 28                # 26 staging columns + source + publication_year
    assert report["fields_compared"] == 10000 * 28
    assert report["mismatch_count"] == 0, report["mismatch_examples"]


def test_special_values_preserved(db, staging):
    report = reconcile(db, staging)
    # Figures measured read-only in the verified Module 4 books.db (book_id <= 10000).
    assert report["negative_publication_years"] == 31      # BCE years kept as negative integers
    assert report["unknown_publication_years"] == 21       # NULL year where the source year is blank
    assert report["unknown_year_with_raw_text"] == 0       # every non-blank year text was an integer
    assert report["empty_raw_isbn"] == 700                 # empty raw isbn stays '' (C5), not NULL
    assert report["null_raw_isbn"] == 0
    assert report["null_raw_isbn13"] == 0


def test_staging_columns_are_module4_columns(staging):
    assert staging.columns[0] == "book_id"
    assert staging.columns[-3:] == ["goodreads_id_clean", "isbn_10_clean", "isbn_13_clean"]
    assert len(staging.columns) == 26
