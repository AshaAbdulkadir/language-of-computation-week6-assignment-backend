"""Loan request and response models."""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, StrictInt

from app.rules import DB_INT_MAX
from app.schemas.common import PageInfo, RequestModel

LoanStatus = Literal["on_loan", "due_soon", "overdue", "returned"]
LoanFilter = Literal["all", "active", "on_loan", "due_soon", "overdue", "returned"]
LoanSort = Literal["due_on", "checked_out_on", "returned_on", "loan_id"]


class LoanCreate(RequestModel):
    """Checkout. The server picks the copy and sets both dates (B8): sending
    checked_out_on, due_on, or any other field is rejected with 422."""

    book_id: StrictInt = Field(ge=1, le=DB_INT_MAX)
    member_id: StrictInt = Field(ge=1, le=DB_INT_MAX)


class LoanBook(BaseModel):
    book_id: int
    title: str
    authors: str


class LoanMember(BaseModel):
    member_id: int
    full_name: str
    email: str


class Loan(BaseModel):
    loan_id: int
    status: LoanStatus = Field(description="Computed from the dates and the server's today (as_of).")
    checked_out_on: date
    due_on: date
    returned_on: Optional[date]
    days_overdue: int = Field(description="Days past due for an unreturned overdue loan; otherwise 0.")
    copy_id: int
    book: LoanBook
    member: LoanMember


class LoanCounts(BaseModel):
    """Counts for every status tab. They honor q, member_id, and book_id, and
    ignore status, page, and page_size (B6)."""

    all: int
    active: int = Field(description="Unreturned: on_loan + due_soon + overdue.")
    on_loan: int
    due_soon: int
    overdue: int
    returned: int


class LoanPage(PageInfo):
    as_of: date
    counts: LoanCounts
    items: List[Loan]
