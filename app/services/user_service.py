"""Application service for users. No HTTP handling and no SQL."""
from app.db import user_repository
from app.domain.models import User
from app.services.errors import ConflictError, InvalidRequestError, NotFoundError

MAX_USERNAME_LENGTH = 30


def _clean_username(username: str) -> str:
    username = username.strip()
    if not username:
        raise InvalidRequestError("username must not be empty")
    if len(username) > MAX_USERNAME_LENGTH:
        raise InvalidRequestError(f"username must be at most {MAX_USERNAME_LENGTH} characters")
    return username


def create_user(username: str) -> User:
    try:
        return user_repository.create_user(_clean_username(username))
    except user_repository.DuplicateUsernameError:
        raise ConflictError("username already taken")


def get_user(user_id: int) -> User:
    user = user_repository.get_user(user_id)
    if user is None:
        raise NotFoundError("user not found")
    return user


def list_users(limit: int, offset: int) -> list[User]:
    return user_repository.list_users(limit, offset)


def rename_user(user_id: int, username: str) -> User:
    get_user(user_id)
    try:
        return user_repository.update_username(user_id, _clean_username(username))
    except user_repository.DuplicateUsernameError:
        raise ConflictError("username already taken")


def delete_user(user_id: int) -> None:
    if not user_repository.delete_user(user_id):
        raise NotFoundError("user not found")
