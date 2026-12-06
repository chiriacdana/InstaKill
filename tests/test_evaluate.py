"""Tests for scripts/evaluate.py, on small fixture databases in a temporary directory (never instakill.db)."""
import importlib.util
import math
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.api import feed as feed_api
from app.db import database
from app.services import feed_service

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "evaluate.py"
CUTOFF = "2020-02-01 00:00:00"
GENRES = ["Comedy", "Drama", "Action|Comedy", "Drama|Romance", ""]


def load_script():
    spec = importlib.util.spec_from_file_location("evaluate", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evaluate = load_script()


def at(days, hours=0):
    return (datetime(2020, 1, 1) + timedelta(days=days, hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


@pytest.fixture
def fixture_db(tmp_path, monkeypatch):
    """6 users, 40 posts (one a day from 2020-01-02), likes and follows on both sides of CUTOFF (2020-02-01)."""
    path = tmp_path / "fixture.db"
    monkeypatch.setattr(database, "DB_PATH", path)   # the app's own connection points here, not at instakill.db
    database.init_db()
    with sqlite3.connect(path) as conn:
        conn.executemany("INSERT INTO user (id, username, created_at) VALUES (?, ?, ?)",
                         [(u, f"user{u}", at(0)) for u in range(1, 7)])
        conn.executemany("INSERT INTO post (id, user_id, content, genres, created_at) VALUES (?, ?, ?, ?, ?)",
                         [(p, p % 6 + 1, f"post {p}", GENRES[p % len(GENRES)], at(p)) for p in range(1, 41)])
        likes = [(u, p, at(p + 2 + u % 3, u)) for u in range(1, 7) for p in range(1, 41)
                 if (p + u) % 3 == 0 and p % 6 + 1 != u]
        conn.executemany('INSERT INTO "like" (user_id, post_id, created_at) VALUES (?, ?, ?)', likes)
        conn.executemany("INSERT INTO follow (follower_id, followee_id, created_at) VALUES (?, ?, ?)",
                         [(1, 2, at(5)), (2, 3, at(10)), (3, 4, at(35)), (4, 5, at(38))])
    return path


# ------------------------------------------------------------ NDCG@10 on hand-made rankings

def test_ndcg_no_relevant_post_in_the_ranking():
    assert evaluate.ndcg_at_k([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], {99, 100}) == 0.0


def test_ndcg_all_relevant_posts_first():
    assert evaluate.ndcg_at_k([7, 8, 1, 2, 3, 4, 5, 6, 9, 10], {7, 8}) == pytest.approx(1.0)


def test_ndcg_one_relevant_post_at_position_3():
    # position 3 = index 2: DCG = 1 / log2(4) = 0.5, ideal DCG = 1 / log2(2) = 1
    assert evaluate.ndcg_at_k([1, 2, 42, 4, 5, 6, 7, 8, 9, 10], {42}) == pytest.approx(1 / math.log2(4))


# ------------------------------------------------------------ no leakage

def test_snapshot_contains_nothing_at_or_after_the_cutoff(fixture_db, tmp_path):
    snapshot = tmp_path / "snapshot.db"
    evaluate.make_snapshot(fixture_db, CUTOFF, snapshot)
    with sqlite3.connect(snapshot) as conn:
        for table in ('"like"', "post", "follow", "user"):
            late = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE created_at >= ?", (CUTOFF,)).fetchone()[0]
            assert late == 0, f"{table} has rows from the future"
        assert conn.execute('SELECT COUNT(*) FROM "like"').fetchone()[0] > 0
        assert conn.execute("SELECT COUNT(*) FROM follow").fetchone()[0] == 2
    with sqlite3.connect(fixture_db) as conn:   # the original database is untouched
        assert conn.execute("SELECT COUNT(*) FROM post").fetchone()[0] == 40


# ------------------------------------------------------------ determinism

def test_two_runs_give_identical_reports(fixture_db, tmp_path):
    for name in ("run1", "run2"):
        evaluate.main(["--db", str(fixture_db), "--cutoff", CUTOFF, "--seed", "42", "--out", str(tmp_path / name)])
    for report in ("eval_results.csv", "baseline_table.md"):
        assert (tmp_path / "run1" / report).read_bytes() == (tmp_path / "run2" / report).read_bytes()
    rows = (tmp_path / "run1" / "eval_results.csv").read_text().splitlines()
    assert rows[0] == "user_id,strategy,ndcg_at_10,n_relevant,user_group"
    assert len(rows) > 1
    assert (tmp_path / "run1" / "dashboard.html").read_text().count("data:image/png;base64,") == 3


# ------------------------------------------------------------ the product, not a copy of it

def test_script_asks_the_same_service_function_as_get_feed(fixture_db, monkeypatch):
    assert feed_api.get_feed is feed_service.get_feed, "GET /feed must call app.services.feed_service.get_feed"
    original = feed_service.get_feed
    calls = []

    def counting(user_id, limit, strategy, now, model=None):
        calls.append((user_id, limit, strategy, now))
        return original(user_id, limit, strategy, now, model)

    monkeypatch.setattr(feed_service, "get_feed", counting)
    rows, meta = evaluate.evaluate(fixture_db, CUTOFF, 42)
    assert meta["users"] > 0
    assert len(calls) == 3 * meta["users"]   # chronological, for_you and learned for each user; popularity is local
    assert {c[2] for c in calls} == {"chronological", "for_you", "learned"}
    assert all(limit == 10 and now == datetime(2020, 2, 1) for _, limit, _, now in calls)
    assert len(rows) == 4 * meta["users"]
