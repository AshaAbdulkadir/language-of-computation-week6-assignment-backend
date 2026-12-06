"""Models shared by every endpoint, documented in /openapi.json."""

from typing import List, Literal

from pydantic import BaseModel, ConfigDict

SortOrder = Literal["asc", "desc"]


class RequestModel(BaseModel):
    """Base for request bodies: unknown fields are rejected (422), never ignored,
    and surrounding whitespace is trimmed from strings."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ErrorDetail(BaseModel):
    location: str
    field: str
    message: str


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: List[ErrorDetail] = []


class ErrorResponse(BaseModel):
    """The body of every error response (D11)."""

    error: ErrorInfo


class PageInfo(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


_DESCRIPTIONS = {
    404: "The record does not exist (code not_found).",
    409: "A business rule prevents the change. See error.code.",
    422: "The request is invalid (code validation_error). error.details lists each field.",
    503: "The database is unavailable (code database_unavailable).",
}


def error_responses(*status_codes):
    """OpenAPI documentation for the error responses an endpoint can return."""
    codes = sorted(set(status_codes) | {503})
    return {code: {"model": ErrorResponse, "description": _DESCRIPTIONS[code]} for code in codes}
