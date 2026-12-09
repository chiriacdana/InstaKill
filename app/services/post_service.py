"""Application service for posts.

Coordinates application behavior around the existing domain models in
app/domain/models.py. It contains no HTTP handling and no SQLite calls:
storage goes through app/db/post_repository.py.
"""
from pydantic import BaseModel

from app.db import post_repository, user_repository
from app.domain.models import Post
from app.moderation.spam import OffSpamFilter, SpamFilter, spam_status
from app.services.errors import NotFoundError

MAX_CONTENT_LENGTH = 280


class NewPostRequest(BaseModel):
    """Input for creating a new post."""

    user_id: int
    content: str


class InvalidPostError(ValueError):
    """Raised when a new post request breaks a validation rule."""


def prepare_new_post(request: NewPostRequest) -> Post:
    """Validate a new post request and return a domain Post (not yet saved)."""
    content = request.content.strip()
    if not content:
        raise InvalidPostError("content must not be empty")
    if len(content) > MAX_CONTENT_LENGTH:
        raise InvalidPostError(
            f"content must be at most {MAX_CONTENT_LENGTH} characters"
        )
    if request.user_id <= 0:
        raise InvalidPostError("user_id must be a positive integer")
    return Post(user_id=request.user_id, content=content)


def create_post(request: NewPostRequest, spam_filter: SpamFilter = OffSpamFilter()) -> Post:
    """Validate, check that the author exists, flag spam and save the post (contract: docs/api-contract.md).

    A spam post is flagged, never rejected; a failing filter gives spam_status "unchecked".
    """
    post = prepare_new_post(request)
    if user_repository.get_user(post.user_id) is None:
        raise NotFoundError("user not found")
    post.spam_status = spam_status(spam_filter, post.content)
    return post_repository.create_post(post)


def get_post(post_id: int) -> Post:
    post = post_repository.get_post(post_id)
    if post is None:
        raise NotFoundError("post not found")
    return post


def list_posts(limit: int, offset: int, user_id: int | None = None) -> list[Post]:
    return post_repository.list_posts_page(limit, offset, user_id)


def edit_post(post_id: int, content: str, spam_filter: SpamFilter = OffSpamFilter()) -> Post:
    """Change the content of a post, with the same content rules as a new post, and check it again."""
    current = get_post(post_id)
    checked = prepare_new_post(NewPostRequest(user_id=current.user_id, content=content))
    return post_repository.update_content(post_id, checked.content,
                                          spam_status(spam_filter, checked.content))


def delete_post(post_id: int) -> None:
    if not post_repository.delete_post(post_id):
        raise NotFoundError("post not found")
