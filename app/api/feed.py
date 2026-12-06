"""HTTP edge for the feed: parses query parameters and formats the response."""
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.services.feed_service import ModelUnavailableError, UserNotFoundError, get_feed

router = APIRouter()

MAX_LIMIT = 50


class FeedPostOut(BaseModel):
    post_id: int
    user_id: int
    content: str
    created_at: datetime
    score: float | None = None


class FeedResponse(BaseModel):
    user_id: int
    strategy: str
    posts: list[FeedPostOut]


@router.get("/feed", response_model=FeedResponse, response_model_exclude_none=True)
def feed(
    request: Request,
    user_id: Annotated[int, Query(description="The user whose feed is requested")],
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 20,
    strategy: Literal["for_you", "chronological", "learned"] = "for_you",
) -> FeedResponse:
    # SQLite stores created_at as UTC without a timezone, so "now" is naive UTC too.
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        # like_model.npz is loaded once at startup (app/main.py); None if the file is missing.
        model = getattr(request.app.state, "like_model", None)
        items = get_feed(user_id, limit, strategy, now, model)
    except UserNotFoundError:
        raise HTTPException(status_code=404, detail="user not found")
    except ModelUnavailableError:
        raise HTTPException(status_code=503, detail="learned model not available")
    return FeedResponse(
        user_id=user_id,
        strategy=strategy,
        posts=[
            FeedPostOut(
                post_id=item.post.id,
                user_id=item.post.user_id,
                content=item.post.content,
                created_at=item.post.created_at,
                score=item.score,
            )
            for item in items
        ],
    )
