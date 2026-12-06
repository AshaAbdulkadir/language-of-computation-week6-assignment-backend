"""Dashboard and ingestion run models."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.loans import LoanCounts


class BookStats(BaseModel):
    titles: int
    copies: int
    available_copies: int


class MemberStats(BaseModel):
    total: int
    active: int
    suspended: int


class Dashboard(BaseModel):
    as_of: date
    books: BookStats
    members: MemberStats
    loans: LoanCounts


class IngestionRun(BaseModel):
    run_id: int
    recorded_at: datetime
    file_name: str
    sha256: str
    status: str
    rows_read: Optional[int]
    loaded: Optional[int]
    updated: Optional[int]
    skipped: Optional[int]
    rejected: Optional[int]
    warnings: Optional[int]
    review: Optional[int]
