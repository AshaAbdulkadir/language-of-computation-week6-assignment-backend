"""FastAPI dependencies shared by the routers."""

from datetime import date

from fastapi import Request


def get_pool(request: Request):
    return request.app.state.pool


def get_today(request: Request) -> date:
    """Today's date in APP_TIMEZONE (A6). Tests replace app.state.today to freeze it."""
    return request.app.state.today()
