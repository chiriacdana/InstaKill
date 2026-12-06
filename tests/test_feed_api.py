import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import database
from app.main import app

SEED_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "seed_db.py"


def run_seed():
    spec = importlib.util.spec_from_file_location("seed_db", SEED_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.seed()


def test_feed_over_seeded_database(tmp_path, monkeypatch):
    # Use a fresh, seeded database file so the real instakill.db is not touched.
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    run_seed()
    client = TestClient(app)

    response = client.get("/feed", params={"user_id": 1, "limit": 10})
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == 1 and body["strategy"] == "for_you"
    posts = body["posts"]
    assert posts, "alice should get a non-empty feed"
    ids = [p["post_id"] for p in posts]
    assert all(p["user_id"] != 1 for p in posts), "own posts are excluded"
    assert 3 not in ids and 5 not in ids, "posts alice already liked are excluded"
    keys = [(-p["score"], p["post_id"]) for p in posts]
    assert keys == sorted(keys)

    assert client.get("/feed", params={"user_id": 999}).status_code == 404
    assert client.get("/feed").status_code == 422
    assert client.get("/feed", params={"user_id": 1, "limit": 51}).status_code == 422
    assert client.get("/feed", params={"user_id": 1, "strategy": "random"}).status_code == 422
