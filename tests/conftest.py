"""Shared fixtures for the Module 6 tests.

Integration tests run inside the api container (docker compose run --rm api pytest)
against disposable databases on the same PostgreSQL server. They never use the
operational database named by DATABASE_URL:
  * every drop or create passes tests.safety.assert_disposable();
  * the app under test is always built with an explicit test database URL;
  * operational_database_untouched fingerprints the operational database
    (read-only) before and after the session and fails if anything changed.
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from app.config import Settings
from app.ingestion.loader import BOOKS_CSV, run_staging
from app.init_db import initialize
from app.main import create_app
from tests.safety import assert_disposable, database_name, with_database

OPERATIONAL_URL = os.environ.get("DATABASE_URL", "")
TEST_URL = os.environ.get("TEST_DATABASE_URL", "")
TIMEZONE = "America/Chicago"
TEST_ORIGIN = "http://localhost:5173"

FINGERPRINT_SQL = """
SELECT (SELECT count(*) FROM books),
       (SELECT count(*) FROM book_copies),
       (SELECT count(*) FROM members),
       (SELECT count(*) FROM loans),
       (SELECT count(*) FROM loans WHERE returned_on IS NULL),
       (SELECT count(*) FROM ingestion_runs),
       (SELECT coalesce(max(updated_at)::text, '') FROM books),
       (SELECT coalesce(max(updated_at)::text, '') FROM members),
       (SELECT coalesce(max(created_at)::text, '') FROM loans),
       (SELECT coalesce(string_agg(key || '=' || value, ';' ORDER BY key), '') FROM app_meta)
"""


def silent(*args, **kwargs):
    pass


def disposable_url(label):
    """URL of another disposable database next to the main test database."""
    base = database_name(TEST_URL)[: -len("_test")]
    return with_database(TEST_URL, "{}_{}_test".format(base, label))


def recreate_database(url):
    name = assert_disposable(url, OPERATIONAL_URL)
    with psycopg.connect(with_database(url, "postgres"), autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def drop_database(url):
    name = assert_disposable(url, OPERATIONAL_URL)
    with psycopg.connect(with_database(url, "postgres"), autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def operational_fingerprint():
    if not OPERATIONAL_URL:
        return None
    try:
        with psycopg.connect(OPERATIONAL_URL, connect_timeout=3) as conn:
            conn.read_only = True
            return tuple(conn.execute(FINGERPRINT_SQL).fetchone())
    except psycopg.Error as exc:
        return ("unavailable", type(exc).__name__)


@pytest.fixture(scope="session", autouse=True)
def operational_database_untouched():
    before = operational_fingerprint()
    yield
    after = operational_fingerprint()
    assert after == before, "The operational database changed during the test session: {} -> {}".format(before, after)


@pytest.fixture(scope="session")
def test_db_url():
    if not TEST_URL:
        pytest.skip("TEST_DATABASE_URL is not set. Run the tests with: docker compose run --rm api pytest")
    recreate_database(TEST_URL)
    yield TEST_URL
    drop_database(TEST_URL)


@pytest.fixture(scope="session")
def init_summary(test_db_url):
    """Initialize the main test database once, exactly as the application does."""
    return initialize(test_db_url, TIMEZONE, seed_demo_data=True, log=silent)


@pytest.fixture(scope="session")
def db(test_db_url, init_summary):
    """An autocommit connection for assertions. Tests that write must use
    db.transaction(force_rollback=True) so the shared database stays unchanged."""
    with psycopg.connect(test_db_url, autocommit=True) as conn:
        yield conn


@pytest.fixture(scope="session")
def staging(tmp_path_factory):
    """An independent run of the unchanged Module 4 engine on books.csv."""
    return run_staging(BOOKS_CSV, str(tmp_path_factory.mktemp("staging")))


@pytest.fixture
def disposable_db():
    """Factory for extra disposable databases, dropped after the test."""
    created = []

    def make(label):
        url = disposable_url(label)
        recreate_database(url)
        created.append(url)
        return url

    yield make
    for url in created:
        drop_database(url)


def make_client(database_url):
    settings = Settings(database_url=database_url, cors_origins=[TEST_ORIGIN], app_timezone=TIMEZONE,
                        seed_demo_data=True)
    return TestClient(create_app(settings))
