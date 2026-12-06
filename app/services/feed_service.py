"""Application service for the feed.

Chooses the candidate posts, gathers the signals through the repositories and
calls the pure ranking function. It contains no HTTP handling and no SQL.
"""
import heapq
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np

from app.db import feed_repository, post_repository
from app.domain.models import Post
from app.feed.learned import DAY, LearnedInputs, compute_signals, predict, top_k
from app.feed.ranking import DEFAULT_WEIGHTS, FeedSignals, rank_feed

STRATEGIES = ("for_you", "chronological", "learned")


class UserNotFoundError(LookupError):
    """Raised when the feed is asked for a user that does not exist."""


class ModelUnavailableError(RuntimeError):
    """Raised when strategy=learned is asked but like_model.npz was not loaded."""


@dataclass(frozen=True)
class FeedItem:
    post: Post
    score: float | None  # set for for_you (weighted sum) and learned (P(like)), not for chronological


def _seconds(moment: datetime | str) -> float:
    """SQLite stores times as naive UTC: turn one into seconds since 1970."""
    if isinstance(moment, str):
        moment = datetime.fromisoformat(moment)
    return moment.replace(tzinfo=timezone.utc).timestamp()


def get_feed(
    user_id: int, limit: int, strategy: str, now: datetime, model: dict | None = None
) -> list[FeedItem]:
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy: {strategy}")
    if strategy == "learned" and model is None:
        raise ModelUnavailableError("like_model.npz is not loaded")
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

    if strategy == "learned":
        return _learned_feed(user_id, candidates, limit, now, model)

    signals = FeedSignals(
        followed_authors=frozenset(feed_repository.list_followed_ids(user_id)),
        like_counts=feed_repository.count_likes_per_post(),
    )
    ranked = rank_feed(candidates, signals, now, DEFAULT_WEIGHTS, limit)
    return [FeedItem(post=r.post, score=r.score) for r in ranked]


def _learned_feed(
    user_id: int, candidates: list[Post], limit: int, now: datetime, model: dict
) -> list[FeedItem]:
    """Score every candidate with the Week 5 network in one vectorised call and keep the best `limit`."""
    if not candidates:
        return []
    now_s = _seconds(now)
    posts = post_repository.list_posts()
    position = {post.id: i for i, post in enumerate(posts)}
    genre_names = sorted({g for post in posts for g in post.genres})
    genre_column = {g: j for j, g in enumerate(genre_names)}
    genres = np.zeros((len(posts), len(genre_names)))
    for i, post in enumerate(posts):
        for g in post.genres:
            genres[i, genre_column[g]] = 1.0

    # Only the past: likes after `now` are ignored, like in the lab.
    likes = [(u, position[p], _seconds(t)) for u, p, t in feed_repository.list_likes()]
    likes = [(u, row, ts) for u, row, ts in likes if ts < now_s]
    like_user = np.array([u for u, _, _ in likes], dtype=np.int64)
    like_row = np.array([row for _, row, _ in likes], dtype=np.int64)
    like_ts = np.array([ts for _, _, ts in likes], dtype=float)
    in_window = like_ts >= now_s - float(model["popularity_days"]) * DAY
    mine = like_user == user_id

    inputs = LearnedInputs(
        first_seen=np.array([_seconds(post.created_at) for post in posts]),
        genres=genres,
        recent_likes=np.bincount(like_row[in_window], minlength=len(posts)).astype(float),
        lifetime_likes=np.bincount(like_row, minlength=len(posts)).astype(float),
        user_genre_counts=genres[like_row[mine]].sum(axis=0),
        user_likes=int(mine.sum()),
    )
    rows = np.array([position[post.id] for post in candidates], dtype=np.int64)
    scores = predict(model, compute_signals(model, inputs, rows, now_s))
    best = top_k(scores, np.array([post.id for post in candidates]), limit)
    return [FeedItem(post=candidates[i], score=float(scores[i])) for i in best]
