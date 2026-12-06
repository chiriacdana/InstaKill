"""Application service for follows and likes. No HTTP handling and no SQL."""
from datetime import datetime

from app.db import post_repository, social_repository, user_repository
from app.domain.models import User
from app.services.errors import InvalidRequestError, NotFoundError


def _require_user(user_id: int) -> None:
    if user_repository.get_user(user_id) is None:
        raise NotFoundError("user not found")


def follow(follower_id: int, followee_id: int) -> bool:
    """Returns True if the follow is new, False if it already existed."""
    if follower_id == followee_id:
        raise InvalidRequestError("a user cannot follow themselves")
    _require_user(follower_id)
    _require_user(followee_id)
    return social_repository.add_follow(follower_id, followee_id)


def unfollow(follower_id: int, followee_id: int) -> None:
    if not social_repository.remove_follow(follower_id, followee_id):
        raise NotFoundError("follow not found")


def following(user_id: int) -> list[tuple[User, datetime]]:
    _require_user(user_id)
    rows = social_repository.list_following(user_id)
    return [(User(id=r["id"], username=r["username"]), r["followed_at"]) for r in rows]


def followers(user_id: int) -> list[tuple[User, datetime]]:
    _require_user(user_id)
    rows = social_repository.list_followers(user_id)
    return [(User(id=r["id"], username=r["username"]), r["followed_at"]) for r in rows]


def like(user_id: int, post_id: int) -> tuple[bool, datetime]:
    """Returns (is_new, created_at). Liking twice keeps the first like and its time."""
    _require_user(user_id)
    if post_repository.get_post(post_id) is None:
        raise NotFoundError("post not found")
    is_new = social_repository.add_like(user_id, post_id)
    return is_new, social_repository.get_like_time(user_id, post_id)


def unlike(user_id: int, post_id: int) -> None:
    if not social_repository.remove_like(user_id, post_id):
        raise NotFoundError("like not found")
