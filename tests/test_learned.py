"""Tests for the learned feed: predict and the six signals must match the Week 5 notebook."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.feed.learned import DAY, LearnedInputs, compute_signals, load_model, predict, top_k
from app.main import app

SEED_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "seed_db.py"

# Printed by the export cell of week05/solution.ipynb: signals (6) -> P(like).
GOLDEN_ROWS = [
    ([0.020159, 0.15, 0.0, 0.222999, 0.518748, 0.675891], 0.452159),
    ([0.387413, 0.1, 0.0, 0.222999, 0.0, 0.164167], 0.015376),
    ([0.023264, 0.1, 0.0, 0.222999, 0.459336, 0.651094], 0.261051),
]


@pytest.fixture(scope="module")
def model():
    loaded = load_model()
    assert loaded is not None, "models/like_model.npz is missing"
    return loaded


def test_predict_reproduces_the_notebook_golden_rows(model):
    features = np.array([row for row, _ in GOLDEN_ROWS])
    expected = np.array([p for _, p in GOLDEN_ROWS])
    assert np.allclose(predict(model, features), expected, atol=1e-5)


def test_model_file_carries_the_notebook_constants(model):
    assert float(model["half_life_days"]) == 3 * 365
    assert float(model["popularity_days"]) == 365
    assert float(model["activity_cap"]) == 500
    assert float(model["age_cap_days"]) == 25 * 365


def test_signals_match_the_notebook_self_check(model):
    # The notebook's "Self-check 1" world: user 7 liked 3 dramas and 1 comedy; row 4 has 2 recent likes,
    # row 6 one like older than a year. Genre columns: 0 = Comedy, 1 = Drama.
    half_life = float(model["half_life_days"])
    now = half_life * DAY
    genres = np.array([[0, 1], [0, 1], [0, 1], [1, 0], [0, 1], [1, 1], [0, 1]], dtype=float)
    inputs = LearnedInputs(
        first_seen=np.zeros(7),
        genres=genres,
        recent_likes=np.array([1, 1, 1, 1, 2, 0, 0], dtype=float),
        lifetime_likes=np.array([1, 1, 1, 1, 2, 0, 1], dtype=float),
        user_genre_counts=np.array([1.0, 3.0]),
        user_likes=4,
    )
    f = compute_signals(model, inputs, np.array([4, 5, 0, 6]), now)
    assert f.shape == (4, 6)
    assert abs(f[0, 0] - 0.5) < 1e-9                                  # freshness after one half-life
    assert abs(f[0, 1] - 0.75) < 1e-9 and abs(f[1, 1] - 0.5) < 1e-9   # affinity
    assert abs(f[0, 2] - 1.0) < 1e-9 and abs(f[2, 2] - 0.5) < 1e-9    # popularity
    assert abs(f[0, 3] - np.log1p(4) / np.log1p(500)) < 1e-9          # activity
    assert abs(f[0, 4] - 1.0) < 1e-9                                  # lifetime
    assert abs(f[0, 5] - half_life / (25 * 365)) < 1e-9               # age
    assert f[3, 2] == 0.0 and f[3, 4] > 0.0                           # old like: not popular, still in lifetime
    cold = LearnedInputs(**{**inputs.__dict__, "user_genre_counts": np.zeros(2), "user_likes": 0})
    assert compute_signals(model, cold, np.array([4]), now)[0, 1] == 0.0


def test_top_k_breaks_ties_by_post_id():
    scores = np.array([0.2, 0.9, 0.9, 0.5])
    post_ids = np.array([10, 7, 3, 1])
    assert top_k(scores, post_ids, 3).tolist() == [2, 1, 3]


def seeded_client(tmp_path, monkeypatch, like_model):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    spec = importlib.util.spec_from_file_location("seed_db", SEED_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.seed()
    monkeypatch.setattr(app.state, "like_model", like_model, raising=False)
    return TestClient(app)


def test_learned_feed_over_seeded_database(tmp_path, monkeypatch, model):
    client = seeded_client(tmp_path, monkeypatch, model)
    response = client.get("/feed", params={"user_id": 1, "strategy": "learned"})
    assert response.status_code == 200
    posts = response.json()["posts"]
    assert posts and all(p["user_id"] != 1 for p in posts)
    assert all(0.0 <= p["score"] <= 1.0 for p in posts)
    keys = [(-p["score"], p["post_id"]) for p in posts]
    assert keys == sorted(keys)


def test_learned_feed_without_model_is_503(tmp_path, monkeypatch):
    client = seeded_client(tmp_path, monkeypatch, None)
    assert client.get("/feed", params={"user_id": 1, "strategy": "learned"}).status_code == 503
    assert client.get("/feed", params={"user_id": 1}).status_code == 200  # the other strategies still work
