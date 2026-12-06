"""Models shared by every endpoint, documented in /openapi.json."""

from typing import List

from pydantic import BaseModel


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
