"""The learned scorer: the six signals of the Week 5 lab and the trained network, in plain NumPy.

Everything here is pure (no I/O, no clock, no globals) except load_model, which reads the file once.
The signal formulas are copied from the lab's LiveSignals.features; the constants come from the
model file, so the app computes the signals exactly like the notebook that trained the model.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DAY = 86_400  # seconds in a day
FEATURES = ("freshness", "affinity", "popularity", "activity", "lifetime", "age")
MODEL_PATH = Path(__file__).resolve().parent.parent.parent / "models" / "like_model.npz"


def load_model(path: Path = MODEL_PATH) -> dict[str, np.ndarray] | None:
    """Read like_model.npz once. Returns None if the file is missing (the API then answers 503)."""
    if not path.exists():
        return None
    model = dict(np.load(path))
    if tuple(model["features"]) != FEATURES:
        raise ValueError(f"{path}: unexpected signal order {list(model['features'])}")
    return model


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -60, 60)))


def predict(model: dict[str, np.ndarray], features: np.ndarray) -> np.ndarray:
    """Raw signals (n, 6) in the order FEATURES -> P(like) for each row. Same as the lab's predict."""
    x = (features - model["mu"]) / model["sd"]
    hidden = np.tanh(x @ model["W1"] + model["b1"])
    return sigmoid((hidden @ model["W2"] + model["b2"])[:, 0])


@dataclass(frozen=True)
class LearnedInputs:
    """What the six signals need, as NumPy arrays. Row i of every per-post array is the same post."""

    first_seen: np.ndarray      # (P,) post created_at, seconds since 1970 (UTC)
    genres: np.ndarray          # (P, G) 1.0 where the post has that genre
    recent_likes: np.ndarray    # (P,) likes of each post in the last popularity_days days
    lifetime_likes: np.ndarray  # (P,) likes of each post ever
    user_genre_counts: np.ndarray  # (G,) how many liked posts of each genre the user has
    user_likes: int             # how many likes the user has


def compute_signals(model: dict[str, np.ndarray], inputs: LearnedInputs, rows: np.ndarray, now: float) -> np.ndarray:
    """The 6 signals of one user for the posts `rows` (int array) at time `now` (seconds), shape (len(rows), 6)."""
    half_life_days = float(model["half_life_days"])
    activity_cap = float(model["activity_cap"])
    age_cap_days = float(model["age_cap_days"])

    age_days = (now - inputs.first_seen[rows]) / DAY
    freshness = 0.5 ** (age_days / half_life_days)

    counts = inputs.user_genre_counts
    total = counts.sum()
    n_genres = np.maximum(inputs.genres[rows].sum(axis=1), 1.0)
    if total > 0:
        affinity = (inputs.genres[rows] @ counts) / (total * n_genres)
    else:
        affinity = np.zeros(len(rows))  # nothing known about this user

    popularity = inputs.recent_likes[rows] / max(inputs.recent_likes.max(initial=0), 1)
    activity = np.full(len(rows), min(1.0, np.log1p(inputs.user_likes) / np.log1p(activity_cap)))
    lifetime = np.log1p(inputs.lifetime_likes[rows]) / np.log1p(max(inputs.lifetime_likes.max(initial=0), 1))
    age = np.minimum(1.0, age_days / age_cap_days)
    return np.column_stack([freshness, affinity, popularity, activity, lifetime, age])


def top_k(scores: np.ndarray, post_ids: np.ndarray, limit: int) -> np.ndarray:
    """Positions of the best `limit` scores: score descending, then post id ascending."""
    order = np.lexsort((post_ids, -scores))
    return order[:limit]
