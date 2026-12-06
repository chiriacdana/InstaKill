"""Application service for posts.

Coordinates application behavior around the existing domain models in
app/domain/models.py. It contains no HTTP handling and no SQLite calls.
"""
from pydantic import BaseModel

from app.domain.models import Post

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
