"""Application service for the feed.

Chooses the candidate posts, gathers the signals through the repositories and
calls the pure ranking function. It contains no HTTP handling and no SQL.
"""
import heapq
from dataclasses import dataclass
from datetime import datetime

from app.db import feed_repository, post_repository
from app.domain.models import Post
from app.feed.ranking import DEFAULT_WEIGHTS, FeedSignals, rank_feed

STRATEGIES = ("for_you", "chronological")


class UserNotFoundError(LookupError):
    """Raised when the feed is asked for a user that does not exist."""


@dataclass(frozen=True)
class FeedItem:
    post: Post
    score: float | None  # only set for the for_you strategy


def get_feed(user_id: int, limit: int, strategy: str, now: datetime) -> list[FeedItem]:
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy: {strategy}")
    if not feed_repository.user_exists(user_id):
        raise UserNotFoundError(user_id)

    # Candidates: every post except the user's own posts and the posts they already liked.
    liked = feed_repository.list_liked_post_ids(user_id)
    candidates = [
        post
        for post in post_repository.list_posts()
        if post.user_id != user_id and post.id not in liked
    ]

    if strategy == "chronological":
        newest = heapq.nsmallest(
            limit, candidates, key=lambda p: (-p.created_at.timestamp(), p.id)
        )
        return [FeedItem(post=post, score=None) for post in newest]

    signals = FeedSignals(
        followed_authors=frozenset(feed_repository.list_followed_ids(user_id)),
        like_counts=feed_repository.count_likes_per_post(),
    )
    ranked = rank_feed(candidates, signals, now, DEFAULT_WEIGHTS, limit)
    return [FeedItem(post=r.post, score=r.score) for r in ranked]
