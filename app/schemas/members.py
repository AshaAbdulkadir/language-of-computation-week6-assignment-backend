"""Member request and response models."""

import re
from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.rules import EMAIL_MAX, NAME_MAX, PHONE_MAX
from app.schemas.common import PageInfo, RequestModel

MemberStatus = Literal["active", "suspended"]
MemberSort = Literal["last_name", "first_name", "email", "member_since", "member_id"]
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _normalize_email(value):
    if value is None:
        return value
    value = value.strip().lower()
    if not EMAIL_PATTERN.fullmatch(value):
        raise ValueError("Enter a valid email address.")
    return value


def _normalize_phone(value):
    if value is None:
        return None
    return value or None   # already trimmed; an empty string means no phone


class MemberCreate(RequestModel):
    first_name: str = Field(min_length=1, max_length=NAME_MAX)
    last_name: str = Field(min_length=1, max_length=NAME_MAX)
    email: str = Field(max_length=EMAIL_MAX, description="Stored lowercased; must be unique ignoring case.")
    phone: Optional[str] = Field(default=None, max_length=PHONE_MAX)

    _email = field_validator("email")(_normalize_email)
    _phone = field_validator("phone")(_normalize_phone)


class MemberUpdate(RequestModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=NAME_MAX)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=NAME_MAX)
    email: Optional[str] = Field(default=None, max_length=EMAIL_MAX)
    phone: Optional[str] = Field(default=None, max_length=PHONE_MAX, description="null or empty removes the phone.")
    status: Optional[MemberStatus] = None

    _email = field_validator("email")(_normalize_email)
    _phone = field_validator("phone")(_normalize_phone)

    @model_validator(mode="after")
    def _check(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change.")
        for name in ("first_name", "last_name", "email", "status"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError("{} cannot be null.".format(name))
        return self


class Member(BaseModel):
    member_id: int
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: Optional[str]
    member_since: date
    status: MemberStatus
    active_loans: int = Field(description="Unreturned loans, overdue included.")
    overdue_loans: int


class MemberDetail(Member):
    has_loan_history: bool
    deletable: bool


class MemberPage(PageInfo):
    as_of: date
    items: List[Member]
