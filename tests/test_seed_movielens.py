"""Tests for scripts/seed_movielens.py on a tiny hand-made zip (the real MovieLens data is never committed)."""
import importlib.util
import sqlite3
import zipfile
from pathlib import Path

from app.db import database

SEED_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "seed_movielens.py"


def load_seeder():
    spec = importlib.util.spec_from_file_location("seed_movielens", SEED_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tiny_zip(tmp_path):
    # User 1 writes movies 10, 20, 30 (rates them first). User 2 likes all three -> follows user 1.
    # User 3 likes only two of them -> no follow. Movie 40 is rated 3.0 only -> not a like.
    ratings = [
        "userId,movieId,rating,timestamp",
        "1,10,5.0,100", "1,20,4.0,110", "1,30,3.0,120", "1,40,3.0,125",
        "2,10,4.0,200", "2,20,4.5,210", "2,30,4.0,220",
        "3,10,4.0,300", "3,20,5.0,310",
    ]
    movies = [
        "movieId,title,genres",
        "10,Movie A (1990),Drama", "20,Movie B (1991),Comedy|Drama",
        "30,Movie C (1992),(no genres listed)", "40,Movie D (1993),Horror",
    ]
    path = tmp_path / "ml-latest-small.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("ml-latest-small/ratings.csv", "\n".join(ratings) + "\n")
        archive.writestr("ml-latest-small/movies.csv", "\n".join(movies) + "\n")
    return path


def test_mapping_and_follow_rule(tmp_path):
    data = load_seeder().build(tiny_zip(tmp_path))
    assert data["users"] == [(1, "ml_1"), (2, "ml_2"), (3, "ml_3")]
    # Movie D (40) has no like, so it never becomes a post.
    assert [(p[0], p[1], p[2], p[3]) for p in data["posts"]] == [
        (1, 1, "Movie A (1990)", "Drama"),
        (2, 1, "Movie B (1991)", "Comedy|Drama"),
        (3, 1, "Movie C (1992)", ""),
    ]
    assert data["posts"][0][4] == "1970-01-01 00:01:40"  # first rating time, as UTC text
    assert len(data["likes"]) == 7  # ratings >= 4 (user 1's 3.0 on movie C is not a like)
    assert [(a, b) for a, b, _ in data["follows"]] == [(2, 1)]
    assert data["follows"][0][2] == "1970-01-01 00:03:40"  # time of user 2's third like of user 1's posts


def test_seed_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    seeder = load_seeder()
    zip_path = tiny_zip(tmp_path)

    def dump():
        with sqlite3.connect(tmp_path / "test.db") as conn:
            return list(conn.iterdump())

    seeder.seed(zip_path)
    first = dump()
    seeder.seed(zip_path)
    assert dump() == first
