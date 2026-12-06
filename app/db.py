"""PostgreSQL connection pool. All queries use parameterized SQL."""

from psycopg_pool import ConnectionPool

# Seconds to wait for a pooled connection before reporting the database as unavailable.
POOL_TIMEOUT = 3


def create_pool(database_url):
    """Create a pool that is opened by the application's lifespan, not at import time."""
    return ConnectionPool(
        database_url,
        min_size=1,
        max_size=10,
        timeout=POOL_TIMEOUT,
        open=False,
        kwargs={"connect_timeout": POOL_TIMEOUT},
        name="library-api",
    )
