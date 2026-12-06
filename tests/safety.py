"""Guards that keep the tests away from the operational database (correction 4).

Every statement that drops or creates a database goes through
assert_disposable(), which refuses unless the target database name ends in
"_test" and differs from the operational database named by DATABASE_URL.
"""

from urllib.parse import urlsplit, urlunsplit


class UnsafeTestDatabase(RuntimeError):
    pass


def database_name(url):
    return urlsplit(url).path.lstrip("/")


def with_database(url, name):
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path="/" + name))


def assert_disposable(test_url, operational_url):
    """Return the database name if test_url is safe to drop and recreate."""
    name = database_name(test_url)
    if not name.endswith("_test") or name == "_test":
        raise UnsafeTestDatabase("Refusing to use {!r}: test database names must end in '_test'.".format(name))
    if operational_url and database_name(operational_url) == name:
        raise UnsafeTestDatabase("Refusing to use {!r}: it is the operational database.".format(name))
    return name
