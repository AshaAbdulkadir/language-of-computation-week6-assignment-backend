"""Members endpoints."""

from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query, Response

from app.db import read_snapshot, write_transaction
from app.deps import get_pool, get_today
from app.rules import DB_INT_MAX
from app.schemas.common import SortOrder, error_responses
from app.schemas.members import MemberCreate, MemberDetail, MemberPage, MemberSort, MemberStatus, MemberUpdate
from app.services import members as service

router = APIRouter(prefix="/api/members", tags=["members"])

MemberId = Annotated[int, Path(ge=1, le=DB_INT_MAX, description="The member's ID.")]


@router.get("", response_model=MemberPage, summary="List and search members", responses=error_responses(422))
def list_members(
    q: Optional[str] = Query(None, max_length=200,
                             description="Search words; every word must match the first name, last name, or email."),
    status: Optional[MemberStatus] = None,
    sort: MemberSort = "last_name",
    order: SortOrder = "asc",
    page: int = Query(1, ge=1, le=DB_INT_MAX),
    page_size: int = Query(25, ge=1, le=100),
    pool=Depends(get_pool),
    today: date = Depends(get_today),
):
    with read_snapshot(pool) as conn:
        return service.list_members(conn, q, status, sort, order, page, page_size, today)


@router.get("/{member_id}", response_model=MemberDetail, summary="Get one member",
            responses=error_responses(404, 422))
def get_member(member_id: MemberId, pool=Depends(get_pool), today: date = Depends(get_today)):
    with read_snapshot(pool) as conn:
        return service.get_member(conn, member_id, today)


@router.post("", response_model=MemberDetail, status_code=201, summary="Register a member",
             responses=error_responses(409, 422))
def create_member(body: MemberCreate, response: Response, pool=Depends(get_pool), today: date = Depends(get_today)):
    with write_transaction(pool) as conn:
        member = service.create_member(conn, body, today)
    response.headers["Location"] = "/api/members/{}".format(member["member_id"])
    return member


@router.patch("/{member_id}", response_model=MemberDetail, summary="Edit a member or change their status",
              responses=error_responses(404, 409, 422))
def update_member(body: MemberUpdate, member_id: MemberId, pool=Depends(get_pool),
                  today: date = Depends(get_today)):
    with write_transaction(pool) as conn:
        return service.update_member(conn, member_id, body, today)


@router.delete("/{member_id}", status_code=204, summary="Remove a member who has never borrowed",
               responses=error_responses(404, 409, 422))
def delete_member(member_id: MemberId, pool=Depends(get_pool)):
    with write_transaction(pool) as conn:
        service.delete_member(conn, member_id)
    return Response(status_code=204)
