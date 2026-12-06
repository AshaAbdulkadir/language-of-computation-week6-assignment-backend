"""Database-aware health check (D16)."""

from datetime import date
from typing import Literal

import psycopg
from fastapi import APIRouter, Request
from psycopg_pool import PoolTimeout
from pydantic import BaseModel

from app import clock
from app.errors import ApiError
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/api", tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]
    initialized: bool
    books: int
    as_of: date


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check that the API and its database are working",
    responses={503: {"model": ErrorResponse, "description": "The database is unreachable or not yet initialized."}},
)
def health(request: Request):
    pool = request.app.state.pool
    settings = request.app.state.settings
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "SELECT (SELECT value FROM app_meta WHERE key = 'initialized_at'), (SELECT count(*) FROM books)"
            ).fetchone()
    except psycopg.errors.UndefinedTable:
        raise ApiError(503, "database_not_initialized",
                       "The database is reachable but its tables have not been created yet.")
    except (psycopg.Error, PoolTimeout):
        raise ApiError(503, "database_unavailable", "The database cannot be reached.")

    initialized_at, book_count = row
    if initialized_at is None:
        raise ApiError(503, "database_not_initialized",
                       "The database is reachable but the initial data has not been loaded yet.")
    return HealthResponse(status="ok", database="ok", initialized=True, books=book_count,
                          as_of=clock.today(settings.app_timezone))
