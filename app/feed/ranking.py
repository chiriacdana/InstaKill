"""Pure feed ranking: scores candidate posts and keeps the best `limit` with a heap.

No I/O, no clock, no mutation of the inputs: everything comes in as arguments.
"""
import heapq
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from app.domain.models import Post

# A post loses half of its freshness every 30 days.
HALF_LIFE_HOURS = 30 * 24

# Default weights, taken from the Week 4 lab (see README, "Feed").
DEFAULT_WEIGHTS = {"freshness": 1.5, "affinity": 1.0, "popularity": 2.0}


@dataclass(frozen=True)
class FeedSignals:
    """What we know about one user and the posts, computed before ranking."""

    followed_authors: frozenset[int]
    like_counts: Mapping[int, int]  # post_id -> number of likes


@dataclass(frozen=True)
class ScoredPost:
    post: Post
    score: float


def freshness(post: Post, now: datetime) -> float:
    """1.0 for a brand-new post, 0.5 after HALF_LIFE_HOURS, 0.25 after twice that..."""
    age_hours = max((now - post.created_at).total_seconds() / 3600, 0.0)
    return 0.5 ** (age_hours / HALF_LIFE_HOURS)


def affinity(post: Post, signals: FeedSignals) -> float:
    """1.0 if the user follows the post's author, otherwise 0.0."""
    return 1.0 if post.user_id in signals.followed_authors else 0.0


def popularity(post: Post, signals: FeedSignals, max_likes: int) -> float:
    """Likes of this post divided by the likes of the most liked candidate."""
    if max_likes == 0:
        return 0.0
    return signals.like_counts.get(post.id, 0) / max_likes


def rank_feed(
    candidates: Sequence[Post],
    signals: FeedSignals,
    now: datetime,
    weights: Mapping[str, float],
    limit: int,
) -> list[ScoredPost]:
    """Return the top `limit` candidates by score (descending), ties by post id (ascending)."""
    max_likes = max((signals.like_counts.get(p.id, 0) for p in candidates), default=0)
    scored = (
        ScoredPost(
            post=post,
            score=weights["freshness"] * freshness(post, now)
            + weights["affinity"] * affinity(post, signals)
            + weights["popularity"] * popularity(post, signals, max_likes),
        )
        for post in candidates
    )
    return heapq.nsmallest(limit, scored, key=lambda s: (-s.score, s.post.id))
