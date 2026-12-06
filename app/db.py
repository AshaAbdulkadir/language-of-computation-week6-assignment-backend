"""PostgreSQL connection pool and transaction helpers. All queries use parameterized SQL."""

from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Seconds to wait for a pooled connection before reporting the database as unavailable.
POOL_TIMEOUT = 3


def create_pool(database_url):
    """Create a pool that is opened by the application's lifespan, not at import time.
    Rows come back as dictionaries keyed by column name."""
    return ConnectionPool(
        database_url,
        min_size=1,
        max_size=10,
        timeout=POOL_TIMEOUT,
        open=False,
        kwargs={"connect_timeout": POOL_TIMEOUT, "row_factory": dict_row},
        name="library-api",
    )


@contextmanager
def read_snapshot(pool):
    """A read-only REPEATABLE READ transaction: every query inside it sees the
    same snapshot, so a page of items and its counts always agree (S7)."""
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            yield conn


@contextmanager
def write_transaction(pool):
    """A READ COMMITTED read-write transaction, committed on success and rolled
    back on any exception (including business-rule errors)."""
    with pool.connection() as conn:
        with conn.transaction():
            yield conn
