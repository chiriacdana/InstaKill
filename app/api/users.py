"""HTTP edge for users: POST, GET one, list, PATCH, DELETE."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from app.api.errors import to_http
from app.services import user_service
from app.services.errors import ConflictError, InvalidRequestError, NotFoundError

router = APIRouter(prefix="/users", tags=["users"])

SERVICE_ERRORS = (NotFoundError, ConflictError, InvalidRequestError)


class UserIn(BaseModel):
    username: str


class UserOut(BaseModel):
    id: int
    username: str
    created_at: datetime


@router.post("", response_model=UserOut, status_code=201)
def create_user(body: UserIn) -> UserOut:
    try:
        return UserOut(**user_service.create_user(body.username).model_dump())
    except SERVICE_ERRORS as error:
        raise to_http(error)


@router.get("", response_model=list[UserOut])
def list_users(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[UserOut]:
    return [UserOut(**u.model_dump()) for u in user_service.list_users(limit, offset)]


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: int) -> UserOut:
    try:
        return UserOut(**user_service.get_user(user_id).model_dump())
    except SERVICE_ERRORS as error:
        raise to_http(error)


@router.patch("/{user_id}", response_model=UserOut)
def rename_user(user_id: int, body: UserIn) -> UserOut:
    try:
        return UserOut(**user_service.rename_user(user_id, body.username).model_dump())
    except SERVICE_ERRORS as error:
        raise to_http(error)


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int) -> Response:
    try:
        user_service.delete_user(user_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    return Response(status_code=204)
