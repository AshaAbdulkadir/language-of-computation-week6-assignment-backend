"""Books endpoints."""

from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query, Response

from app.db import read_snapshot, write_transaction
from app.deps import get_pool, get_today
from app.rules import DB_INT_MAX
from app.schemas.books import BookCreate, BookDetail, BookPage, BookSort, BookUpdate
from app.schemas.common import SortOrder, error_responses
from app.services import books as service

router = APIRouter(prefix="/api/books", tags=["books"])

BookId = Annotated[int, Path(ge=1, le=DB_INT_MAX, description="The book's ID.")]


@router.get("", response_model=BookPage, summary="List and search books", responses=error_responses(422))
def list_books(
    q: Optional[str] = Query(None, max_length=200, description=(
        "Search words. Every word must match the title, authors, publication year, or an ISBN "
        "(ISBNs may include hyphens or spaces). Case-insensitive.")),
    year: Optional[int] = Query(None, ge=-5000, le=2100, description="Exact publication year; negative means BCE."),
    available: Optional[bool] = Query(None, description="true: at least one copy available; false: none available."),
    sort: BookSort = "title",
    order: SortOrder = "asc",
    page: int = Query(1, ge=1, le=DB_INT_MAX),
    page_size: int = Query(25, ge=1, le=100),
    pool=Depends(get_pool),
):
    with read_snapshot(pool) as conn:
        return service.list_books(conn, q, year, available, sort, order, page, page_size)


@router.get("/{book_id}", response_model=BookDetail, summary="Get one book",
            responses=error_responses(404, 422))
def get_book(book_id: BookId, pool=Depends(get_pool)):
    with read_snapshot(pool) as conn:
        return service.get_book(conn, book_id)


@router.post("", response_model=BookDetail, status_code=201, summary="Add a book (with one copy)",
             responses=error_responses(409, 422))
def create_book(body: BookCreate, response: Response, pool=Depends(get_pool), today: date = Depends(get_today)):
    with write_transaction(pool) as conn:
        book = service.create_book(conn, body, today)
    response.headers["Location"] = "/api/books/{}".format(book["book_id"])
    return book


@router.patch("/{book_id}", response_model=BookDetail, summary="Edit a manually added book",
              description="Only the fields in the book's editable_fields may be sent. Imported books cannot be edited.",
              responses=error_responses(404, 409, 422))
def update_book(body: BookUpdate, book_id: BookId, pool=Depends(get_pool), today: date = Depends(get_today)):
    with write_transaction(pool) as conn:
        return service.update_book(conn, book_id, body, today)


@router.delete("/{book_id}", status_code=204, summary="Delete a manually added book that was never lent",
               responses=error_responses(404, 409, 422))
def delete_book(book_id: BookId, pool=Depends(get_pool)):
    with write_transaction(pool) as conn:
        service.delete_book(conn, book_id)
    return Response(status_code=204)
