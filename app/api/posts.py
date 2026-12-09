"""HTTP edge for posts: POST, GET one, list, PATCH, DELETE."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from app.api.deps import get_spam_filter
from app.api.errors import to_http
from app.moderation.spam import SpamFilter
from app.services import post_service
from app.services.errors import NotFoundError
from app.services.post_service import InvalidPostError, NewPostRequest

router = APIRouter(prefix="/posts", tags=["posts"])

SERVICE_ERRORS = (NotFoundError, InvalidPostError)


class PostPatch(BaseModel):
    content: str


class PostOut(BaseModel):
    id: int
    user_id: int
    content: str
    genres: list[str]
    created_at: datetime
    spam_status: str


@router.post("", response_model=PostOut, status_code=201)
def create_post(body: NewPostRequest, spam_filter: SpamFilter = Depends(get_spam_filter)) -> PostOut:
    try:
        return PostOut(**post_service.create_post(body, spam_filter).model_dump())
    except SERVICE_ERRORS as error:
        raise to_http(error)


@router.get("", response_model=list[PostOut])
def list_posts(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user_id: Annotated[int | None, Query(description="Only the posts of this author")] = None,
) -> list[PostOut]:
    return [PostOut(**p.model_dump()) for p in post_service.list_posts(limit, offset, user_id)]


@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: int) -> PostOut:
    try:
        return PostOut(**post_service.get_post(post_id).model_dump())
    except SERVICE_ERRORS as error:
        raise to_http(error)


@router.patch("/{post_id}", response_model=PostOut)
def edit_post(post_id: int, body: PostPatch,
              spam_filter: SpamFilter = Depends(get_spam_filter)) -> PostOut:
    try:
        return PostOut(**post_service.edit_post(post_id, body.content, spam_filter).model_dump())
    except SERVICE_ERRORS as error:
        raise to_http(error)


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int) -> Response:
    try:
        post_service.delete_post(post_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    return Response(status_code=204)
