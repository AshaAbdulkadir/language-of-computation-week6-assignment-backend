"""One JSON error format for every error response (D11).

    {"error": {"code": "...", "message": "...", "details": [...]}}

Status codes: 404 not_found, 405 method_not_allowed, 409 business-rule codes,
422 validation_error, 500 internal_error, 503 database_unavailable or
database_not_initialized.
"""

import logging

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")

HTTP_CODES = {
    400: "bad_request",
    404: "not_found",
    405: "method_not_allowed",
}


class ApiError(Exception):
    """An error the API reports on purpose, with a stable machine-readable code."""

    def __init__(self, status_code, code, message, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def error_body(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details or []}}


def not_found(entity, identifier):
    return ApiError(404, "not_found", "{} {} does not exist.".format(entity, identifier))


def conflict(code, message):
    return ApiError(409, code, message)


def invalid(field, message, location="body"):
    return ApiError(422, "validation_error", "The request has 1 invalid field.",
                    [{"location": location, "field": field, "message": message}])


def _validation_details(exc):
    details = []
    for err in exc.errors():
        loc = list(err.get("loc", []))
        location = str(loc[0]) if loc else ""
        field = ".".join(str(part) for part in loc[1:])
        details.append({"location": location, "field": field, "message": err.get("msg", "Invalid value.")})
    return details


def install_error_handlers(app: FastAPI):
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        details = _validation_details(exc)
        noun = "field" if len(details) == 1 else "fields"
        message = "The request has {} invalid {}.".format(len(details), noun)
        return JSONResponse(status_code=422, content=error_body("validation_error", message, details))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        code = HTTP_CODES.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else "The request could not be completed."
        if exc.status_code == 404 and message == "Not Found":
            message = "No resource exists at this address."
        return JSONResponse(status_code=exc.status_code, content=error_body(code, message), headers=exc.headers)

    @app.exception_handler(PoolTimeout)
    @app.exception_handler(psycopg.OperationalError)
    async def handle_database_unavailable(request: Request, exc: Exception):
        logger.warning("Database unavailable on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=503, content=error_body(
            "database_unavailable", "The database cannot be reached. Try again shortly."))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unexpected error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content=error_body("internal_error", "An unexpected error occurred."))
