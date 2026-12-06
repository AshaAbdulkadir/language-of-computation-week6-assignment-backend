"""Book request and response models."""

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, StrictInt, model_validator

from app.rules import AUTHORS_MAX, TITLE_MAX
from app.schemas.common import PageInfo, RequestModel

BookSort = Literal["title", "authors", "publication_year", "book_id"]
EditableField = Literal["title", "authors", "isbn", "publication_year"]


class BookCreate(RequestModel):
    title: str = Field(min_length=1, max_length=TITLE_MAX)
    authors: str = Field(min_length=1, max_length=AUTHORS_MAX,
                         description="One text field, for example \"Jane Austen, Another Author\".")
    isbn: Optional[str] = Field(default=None, max_length=32,
                                description="Optional ISBN-10 or ISBN-13; spaces and hyphens allowed.")
    publication_year: Optional[StrictInt] = Field(
        default=None, description="Optional. Negative means BCE; 0 is not allowed; at most the current year.")


class BookUpdate(RequestModel):
    """Only the fields listed in the book's editable_fields may be sent."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=TITLE_MAX)
    authors: Optional[str] = Field(default=None, min_length=1, max_length=AUTHORS_MAX)
    isbn: Optional[str] = Field(default=None, max_length=32, description="null removes the ISBN.")
    publication_year: Optional[StrictInt] = Field(default=None, description="null means unknown.")

    @model_validator(mode="after")
    def _check(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change.")
        for name in ("title", "authors"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError("{} cannot be null.".format(name))
        return self


class BookListItem(BaseModel):
    book_id: int
    source: Literal["csv", "manual"]
    title: str
    authors: str
    isbn_10: Optional[str]
    isbn_13: Optional[str]
    publication_year: Optional[int] = Field(description="Negative means BCE; null when unknown.")
    language_code: Optional[str]
    average_rating: Optional[str] = Field(description="As supplied by goodbooks-10k (text).")
    small_image_url: Optional[str]
    total_copies: int
    available_copies: int


class BookDetail(BookListItem):
    raw: Optional[Dict[str, Optional[str]]] = Field(
        description="The goodbooks-10k supplier fields exactly as stored, for imported books; null for manual books.")
    has_loan_history: bool
    editable_fields: List[EditableField]
    deletable: bool


class BookPage(PageInfo):
    items: List[BookListItem]
