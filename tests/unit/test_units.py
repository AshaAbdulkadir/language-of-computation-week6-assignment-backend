"""Unit tests: no database required."""

from collections import Counter

import pytest

from app.config import load_settings
from app.errors import error_body
from app.ingestion.loader import parse_publication_year
from app.seed import LOAN_PERIOD_DAYS, LOANS, MEMBERS
from tests.safety import UnsafeTestDatabase, assert_disposable

OPERATIONAL = "postgresql://library:pw@db:5432/library"


@pytest.mark.parametrize("raw, expected", [
    ("2008.0", 2008),
    ("-720.0", -720),
    ("-1750.0", -1750),
    ("1997", 1997),
    (" 1984.0 ", 1984),
    (None, None),
    ("", None),
    ("   ", None),
    ("abc", None),
    ("2008.5", None),
    ("NaN", None),
    ("99999.0", None),
])
def test_publication_year_derivation(raw, expected):
    assert parse_publication_year(raw) == expected


@pytest.mark.parametrize("url", [
    "postgresql://library:pw@db:5432/library_test",
    "postgresql://library:pw@db:5432/library_reinit_test",
])
def test_disposable_database_names_are_accepted(url):
    assert assert_disposable(url, OPERATIONAL).endswith("_test")


@pytest.mark.parametrize("url", [
    "postgresql://library:pw@db:5432/library",          # the operational database
    "postgresql://library:pw@db:5432/postgres",
    "postgresql://library:pw@db:5432/library_testing",
    "postgresql://library:pw@db:5432/_test",
    "postgresql://library:pw@db:5432/",
])
def test_unsafe_database_names_are_refused(url):
    with pytest.raises(UnsafeTestDatabase):
        assert_disposable(url, OPERATIONAL)


def test_operational_name_refused_even_with_test_suffix():
    with pytest.raises(UnsafeTestDatabase):
        assert_disposable("postgresql://x@db/library_test", "postgresql://x@db/library_test")


def test_error_body_shape():
    assert error_body("not_found", "Missing.") == {"error": {"code": "not_found", "message": "Missing.", "details": []}}


def test_settings_require_database_url():
    with pytest.raises(RuntimeError):
        load_settings({})


def test_settings_parse_lists_and_booleans():
    s = load_settings({"DATABASE_URL": OPERATIONAL, "CORS_ORIGINS": "http://a, http://b ,", "SEED_DEMO_DATA": "false"})
    assert s.cors_origins == ["http://a", "http://b"]
    assert s.seed_demo_data is False
    with pytest.raises(ValueError):
        load_settings({"DATABASE_URL": OPERATIONAL, "SEED_DEMO_DATA": "maybe"})


def test_seed_plan_follows_rules():
    due_offsets = [checkout + LOAN_PERIOD_DAYS for _, _, checkout, returned in LOANS if returned is None]
    # Both due-soon boundaries, the on-loan boundary, and the overdue boundary are covered.
    for offset in (0, 3, 4, -1):
        assert offset in due_offsets
    # Returns never precede checkout; one return is late, one early.
    returned = [(checkout, ret) for _, _, checkout, ret in LOANS if ret is not None]
    assert all(ret >= checkout for checkout, ret in returned)
    lateness = [ret - (checkout + LOAN_PERIOD_DAYS) for checkout, ret in returned]
    assert any(d > 0 for d in lateness) and any(d < 0 for d in lateness)
    # One member is at the 5-loan maximum and none exceeds it.
    open_per_member = Counter(m for m, _, _, ret in LOANS if ret is None)
    assert max(open_per_member.values()) == 5
    # Each loan uses a different book, members are fictional example.edu people.
    assert len({book for _, book, _, _ in LOANS}) == len(LOANS)
    assert all(email.endswith("@example.edu") for _, _, email, _, _ in MEMBERS)
    assert {"active", "suspended"} <= {status for _, _, _, status, _ in MEMBERS}
    assert any(i not in {m for m, _, _, _ in LOANS} for i in range(len(MEMBERS)))
