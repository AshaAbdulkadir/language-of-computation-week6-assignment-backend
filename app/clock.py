"""The application's notion of "today" (business rule time zone, A6)."""

from datetime import datetime
from zoneinfo import ZoneInfo


def today(timezone_name):
    """Current calendar date in the configured time zone."""
    return datetime.now(ZoneInfo(timezone_name)).date()
