"""Settings read from environment variables (set by docker-compose.yml)."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database_url: str
    cors_origins: list = field(default_factory=list)
    app_timezone: str = "America/Chicago"
    seed_demo_data: bool = True


def _split_list(value):
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_bool(name, value):
    lowered = value.strip().lower()
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    raise ValueError("{} must be true or false, not {!r}".format(name, value))


def load_settings(environ=None):
    env = os.environ if environ is None else environ
    database_url = env.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Start the backend with docker compose.")
    return Settings(
        database_url=database_url,
        cors_origins=_split_list(env.get("CORS_ORIGINS", "")),
        app_timezone=env.get("APP_TIMEZONE", "America/Chicago").strip() or "America/Chicago",
        seed_demo_data=_parse_bool("SEED_DEMO_DATA", env.get("SEED_DEMO_DATA", "true")),
    )
