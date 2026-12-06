import copy
from datetime import datetime, timedelta

from app.domain.models import Post
from app.feed.ranking import DEFAULT_WEIGHTS, FeedSignals, rank_feed

NOW = datetime(2026, 12, 6, 12, 0, 0)


def make_post(post_id, user_id, hours_old):
    return Post(
        id=post_id,
        user_id=user_id,
        content=f"post {post_id}",
        created_at=NOW - timedelta(hours=hours_old),
    )


def test_orders_by_descending_score():
    candidates = [
        make_post(1, 9, hours_old=500),  # old, not followed, no likes
        make_post(2, 7, hours_old=1),    # new, followed author, liked
        make_post(3, 9, hours_old=1),    # new, not followed, no likes
    ]
    signals = FeedSignals(followed_authors=frozenset({7}), like_counts={2: 4})
    ranked = rank_feed(candidates, signals, NOW, DEFAULT_WEIGHTS, limit=3)
    assert [r.post.id for r in ranked] == [2, 3, 1]
    scores = [r.score for r in ranked]
    assert scores == sorted(scores, reverse=True)


def test_equal_scores_use_ascending_post_id():
    candidates = [make_post(i, 9, hours_old=10) for i in (5, 2, 8)]
    signals = FeedSignals(followed_authors=frozenset(), like_counts={})
    ranked = rank_feed(candidates, signals, NOW, DEFAULT_WEIGHTS, limit=2)
    assert [r.post.id for r in ranked] == [2, 5]


def test_same_input_gives_same_output():
    candidates = [make_post(i, i % 3, hours_old=i * 7) for i in range(1, 20)]
    signals = FeedSignals(followed_authors=frozenset({1}), like_counts={4: 2, 9: 5})
    first = rank_feed(candidates, signals, NOW, DEFAULT_WEIGHTS, limit=5)
    second = rank_feed(candidates, signals, NOW, DEFAULT_WEIGHTS, limit=5)
    assert first == second


def test_inputs_are_not_mutated():
    candidates = [make_post(i, i % 3, hours_old=i) for i in range(1, 6)]
    signals = FeedSignals(followed_authors=frozenset({2}), like_counts={1: 3})
    weights = dict(DEFAULT_WEIGHTS)
    before = (copy.deepcopy(candidates), copy.deepcopy(signals), dict(weights))
    rank_feed(candidates, signals, NOW, weights, limit=3)
    assert (candidates, signals, weights) == before
