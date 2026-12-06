"""HTTP edge for follows and likes."""
from datetime import datetime

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.api.errors import to_http
from app.services import social_service
from app.services.errors import InvalidRequestError, NotFoundError

router = APIRouter(tags=["follows and likes"])

SERVICE_ERRORS = (NotFoundError, InvalidRequestError)


class FollowIn(BaseModel):
    follower_id: int
    followee_id: int


class FollowOut(BaseModel):
    follower_id: int
    followee_id: int


class FollowedUserOut(BaseModel):
    id: int
    username: str
    followed_at: datetime


class LikeIn(BaseModel):
    user_id: int
    post_id: int


class LikeOut(BaseModel):
    user_id: int
    post_id: int
    created_at: datetime


@router.post("/follows", response_model=FollowOut, status_code=201)
def follow(body: FollowIn, response: Response) -> FollowOut:
    try:
        is_new = social_service.follow(body.follower_id, body.followee_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    if not is_new:
        response.status_code = 200  # already following: nothing changed
    return FollowOut(follower_id=body.follower_id, followee_id=body.followee_id)


@router.delete("/follows/{follower_id}/{followee_id}", status_code=204)
def unfollow(follower_id: int, followee_id: int) -> Response:
    try:
        social_service.unfollow(follower_id, followee_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    return Response(status_code=204)


@router.get("/users/{user_id}/following", response_model=list[FollowedUserOut])
def following(user_id: int) -> list[FollowedUserOut]:
    try:
        pairs = social_service.following(user_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    return [FollowedUserOut(id=u.id, username=u.username, followed_at=t) for u, t in pairs]


@router.get("/users/{user_id}/followers", response_model=list[FollowedUserOut])
def followers(user_id: int) -> list[FollowedUserOut]:
    try:
        pairs = social_service.followers(user_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    return [FollowedUserOut(id=u.id, username=u.username, followed_at=t) for u, t in pairs]


@router.post("/likes", response_model=LikeOut, status_code=201)
def like(body: LikeIn, response: Response) -> LikeOut:
    try:
        is_new, created_at = social_service.like(body.user_id, body.post_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    if not is_new:
        response.status_code = 200  # already liked: the first like and its time are kept
    return LikeOut(user_id=body.user_id, post_id=body.post_id, created_at=created_at)


@router.delete("/likes/{user_id}/{post_id}", status_code=204)
def unlike(user_id: int, post_id: int) -> Response:
    try:
        social_service.unlike(user_id, post_id)
    except SERVICE_ERRORS as error:
        raise to_http(error)
    return Response(status_code=204)
