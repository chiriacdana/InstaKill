"""Seeds InstaKill from the MovieLens latest-small zip that you downloaded yourself.

Usage (from the instakill folder):
    PYTHONPATH=. .venv/bin/python scripts/seed_movielens.py path/to/ml-latest-small.zip

The data is read straight from the zip and is never copied into the repository.

Mapping (the same proxy as the Week 4 and Week 5 labs):
- users: the MAX_USERS MovieLens users with the most likes (ties: smaller userId first),
  named "ml_<userId>".
- posts: the MAX_POSTS movies with the most likes from those users (ties: smaller movieId first).
  content = the movie title, genres = the movie genres. A post "appears" the first time one of
  the selected users rated the movie: that rating's time is the post's created_at and that user
  is its author (ties: smaller userId).
- likes: every rating of 4 or more by a selected user on a selected movie, with the rating's time
  as created_at.
- follows (our rule): user A follows user B when A liked at least FOLLOW_AFTER_LIKES posts written
  by B; the follow's created_at is the time of that like. A user never follows themselves.

Deterministic and idempotent: the four tables are emptied and refilled in one transaction, with
fixed ids (users 1..MAX_USERS by userId, posts 1..MAX_POSTS by created_at), so running it twice
gives the same database. It replaces whatever was in the database (also the seed_db.py data).
"""
import csv
import io
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.db.database import get_connection, init_db

MAX_USERS = 200
MAX_POSTS = 2_000
LIKE_THRESHOLD = 4.0
FOLLOW_AFTER_LIKES = 3


def read_csv(archive: zipfile.ZipFile, name: str) -> list[dict]:
    member = next(m for m in archive.namelist() if m.endswith("/" + name) or m == name)
    with archive.open(member) as raw:
        return list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8")))


def sql_time(timestamp: int) -> str:
    """Seconds since 1970 -> the 'YYYY-MM-DD HH:MM:SS' UTC text SQLite's datetime('now') uses."""
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def build(zip_path: Path) -> dict:
    """Pure mapping from the zip to rows for the four tables (no database access)."""
    with zipfile.ZipFile(zip_path) as archive:
        ratings = [
            (int(r["userId"]), int(r["movieId"]), float(r["rating"]), int(r["timestamp"]))
            for r in read_csv(archive, "ratings.csv")
        ]
        movies = {
            int(r["movieId"]): (r["title"], [g for g in r["genres"].split("|") if g != "(no genres listed)"])
            for r in read_csv(archive, "movies.csv")
        }

    likes_per_user = Counter(u for u, _, rating, _ in ratings if rating >= LIKE_THRESHOLD)
    users = sorted(sorted(likes_per_user, key=lambda u: (-likes_per_user[u], u))[:MAX_USERS])
    user_id = {u: i + 1 for i, u in enumerate(users)}

    ratings = [r for r in ratings if r[0] in user_id]
    likes_per_movie = Counter(m for _, m, rating, _ in ratings if rating >= LIKE_THRESHOLD)
    chosen = set(sorted(likes_per_movie, key=lambda m: (-likes_per_movie[m], m))[:MAX_POSTS])

    first = {}  # movieId -> (timestamp, userId) of the first rating by a selected user
    for u, m, _, ts in ratings:
        if m in chosen and (m not in first or (ts, u) < first[m]):
            first[m] = (ts, u)
    ordered = sorted(chosen, key=lambda m: (first[m][0], m))
    post_id = {m: i + 1 for i, m in enumerate(ordered)}
    posts = [
        (post_id[m], user_id[first[m][1]], movies[m][0], "|".join(movies[m][1]), sql_time(first[m][0]))
        for m in ordered
    ]
    author = {post_id[m]: user_id[first[m][1]] for m in ordered}

    likes = sorted(
        ((user_id[u], post_id[m], ts) for u, m, rating, ts in ratings if m in chosen and rating >= LIKE_THRESHOLD),
        key=lambda like: (like[2], like[0], like[1]),  # oldest first
    )

    follows = {}  # (follower, followee) -> time of the FOLLOW_AFTER_LIKES-th like
    liked_from = defaultdict(int)
    for liker, post, ts in likes:
        writer = author[post]
        if liker == writer or (liker, writer) in follows:
            continue
        liked_from[(liker, writer)] += 1
        if liked_from[(liker, writer)] == FOLLOW_AFTER_LIKES:
            follows[(liker, writer)] = ts

    return {
        "users": [(user_id[u], f"ml_{u}") for u in users],
        "posts": posts,
        "likes": [(u, p, sql_time(ts)) for u, p, ts in likes],
        "follows": [(a, b, sql_time(ts)) for (a, b), ts in sorted(follows.items())],
    }


def seed(zip_path: Path) -> dict:
    data = build(zip_path)
    init_db()
    with get_connection() as conn:  # one transaction: all or nothing
        for table in ('"like"', "follow", "post", "user"):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('user', 'post')")
        # Every user "joined" when their first post or like happened, never in the future.
        first_activity = {}
        for _, author_id, _, _, created_at in data["posts"]:
            first_activity[author_id] = min(created_at, first_activity.get(author_id, created_at))
        for liker, _, created_at in data["likes"]:
            first_activity[liker] = min(created_at, first_activity.get(liker, created_at))
        conn.executemany(
            "INSERT INTO user (id, username, created_at) VALUES (?, ?, ?)",
            [(uid, name, first_activity[uid]) for uid, name in data["users"]],
        )
        conn.executemany(
            "INSERT INTO post (id, user_id, content, genres, created_at) VALUES (?, ?, ?, ?, ?)",
            data["posts"],
        )
        conn.executemany('INSERT INTO "like" (user_id, post_id, created_at) VALUES (?, ?, ?)', data["likes"])
        conn.executemany(
            "INSERT INTO follow (follower_id, followee_id, created_at) VALUES (?, ?, ?)", data["follows"]
        )
    return {name: len(rows) for name, rows in data.items()}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python scripts/seed_movielens.py path/to/ml-latest-small.zip")
    counts = seed(Path(sys.argv[1]))
    print(f"Seeded {counts['users']} users, {counts['posts']} posts, {counts['likes']} likes and {counts['follows']} follows.")
