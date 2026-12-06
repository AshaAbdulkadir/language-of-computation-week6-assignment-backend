"""FastAPI application. Run with "python -m app.main": initialize, then serve.

The OpenAPI specification is served at /openapi.json and the interactive
documentation at /docs (FastAPI defaults). All API routes start with /api.
"""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import load_settings
from app.db import create_pool
from app.errors import install_error_handlers
from app.init_db import initialize
from app import clock
from app.routers import books, dashboard, health, loans, members

DESCRIPTION = (
    "Library API for MSAI-5523 Module 6: books, members, and loans, built on the "
    "goodbooks-10k dataset. Local academic application with no authentication; "
    "not a production service (D14)."
)


def create_app(settings=None):
    settings = settings or load_settings()
    pool = create_pool(settings.database_url)

    @asynccontextmanager
    async def lifespan(app):
        pool.open(wait=False)
        try:
            yield
        finally:
            pool.close()

    app = FastAPI(title="Library API", version="1.0.0", description=DESCRIPTION, lifespan=lifespan)
    app.state.settings = settings
    app.state.pool = pool
    # Today's date in APP_TIMEZONE; tests replace this to freeze the date.
    app.state.today = lambda: clock.today(settings.app_timezone)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    install_error_handlers(app)
    for router in (health.router, dashboard.router, books.router, members.router, loans.router):
        app.include_router(router)
    return app


def main():
    settings = load_settings()
    initialize(settings.database_url, settings.app_timezone, settings.seed_demo_data)
    # A single worker: enough for a local application, and initialization
    # has already finished before any request is served.
    uvicorn.run(create_app(settings), host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
