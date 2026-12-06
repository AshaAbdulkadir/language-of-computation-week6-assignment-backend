"""Loans endpoints."""

from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query, Response

from app.db import read_snapshot, write_transaction
from app.deps import get_pool, get_today
from app.rules import DB_INT_MAX
from app.schemas.common import SortOrder, error_responses
from app.schemas.loans import Loan, LoanCreate, LoanFilter, LoanPage, LoanSort
from app.services import loans as service

router = APIRouter(prefix="/api/loans", tags=["loans"])

LoanId = Annotated[int, Path(ge=1, le=DB_INT_MAX, description="The loan's ID.")]


@router.get("", response_model=LoanPage, summary="List loans, with complete counts for every status tab",
            responses=error_responses(422))
def list_loans(
    status: LoanFilter = Query("all", description="all, active (unreturned), on_loan, due_soon, overdue, or returned."),
    q: Optional[str] = Query(None, max_length=200, description=(
        "Search words; every word must match the book title, authors, or the member's name or email.")),
    member_id: Optional[int] = Query(None, ge=1, le=DB_INT_MAX),
    book_id: Optional[int] = Query(None, ge=1, le=DB_INT_MAX),
    sort: LoanSort = "due_on",
    order: SortOrder = "asc",
    page: int = Query(1, ge=1, le=DB_INT_MAX),
    page_size: int = Query(25, ge=1, le=100),
    pool=Depends(get_pool),
    today: date = Depends(get_today),
):
    with read_snapshot(pool) as conn:
        return service.list_loans(conn, status, q, member_id, book_id, sort, order, page, page_size, today)


@router.get("/{loan_id}", response_model=Loan, summary="Get one loan", responses=error_responses(404, 422))
def get_loan(loan_id: LoanId, pool=Depends(get_pool), today: date = Depends(get_today)):
    with read_snapshot(pool) as conn:
        return service.get_loan(conn, loan_id, today)


@router.post("", response_model=Loan, status_code=201, summary="Check out a book",
             description=("The server chooses an available copy, sets checked_out_on to today and due_on to "
                          "today + 14 days. Fails with 409 if the member is suspended, already has 5 unreturned "
                          "loans, already has this book, or no copy is available."),
             responses=error_responses(404, 409, 422))
def checkout(body: LoanCreate, response: Response, pool=Depends(get_pool), today: date = Depends(get_today)):
    with write_transaction(pool) as conn:
        loan = service.checkout(conn, body.book_id, body.member_id, today)
    response.headers["Location"] = "/api/loans/{}".format(loan["loan_id"])
    return loan


@router.post("/{loan_id}/return", response_model=Loan, summary="Return a loan",
             description="Sets returned_on to today. Allowed for suspended members. A loan can be returned once.",
             responses=error_responses(404, 409, 422))
def return_loan(loan_id: LoanId, pool=Depends(get_pool), today: date = Depends(get_today)):
    with write_transaction(pool) as conn:
        return service.return_loan(conn, loan_id, today)
