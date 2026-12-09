"""Repository boundary for posts: all the SQL about the post table."""
import sqlite3

from app.db.database import get_connection
from app.domain.models import Post

_COLUMNS = "id, user_id, content, genres, created_at, spam_status"


def _to_post(row: sqlite3.Row) -> Post:
    data = dict(row)
    data["genres"] = [g for g in data["genres"].split("|") if g]
    return Post(**data)


def list_posts() -> list[Post]:
    """Return every stored post as a domain Post, ordered by id."""
    with get_connection() as conn:
        rows = conn.execute(f"SELECT {_COLUMNS} FROM post ORDER BY id").fetchall()
    return [_to_post(row) for row in rows]


def list_posts_page(limit: int, offset: int, user_id: int | None = None) -> list[Post]:
    """One page of posts ordered by id, optionally only the posts of one author."""
    with get_connection() as conn:
        if user_id is None:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM post ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
        else:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM post WHERE user_id = ? ORDER BY id LIMIT ? OFFSET ?",
                (user_id, limit, offset),
            ).fetchall()
    return [_to_post(row) for row in rows]


def get_post(post_id: int) -> Post | None:
    with get_connection() as conn:
        row = conn.execute(f"SELECT {_COLUMNS} FROM post WHERE id = ?", (post_id,)).fetchone()
    return _to_post(row) if row else None


def create_post(post: Post) -> Post:
    """Save a new post (created_at is set by the database) and return it with its id."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO post (user_id, content, genres, spam_status) VALUES (?, ?, ?, ?)",
            (post.user_id, post.content, "|".join(post.genres), post.spam_status),
        )
    return get_post(cursor.lastrowid)


def update_content(post_id: int, content: str, spam_status: str) -> Post | None:
    with get_connection() as conn:
        conn.execute("UPDATE post SET content = ?, spam_status = ? WHERE id = ?",
                     (content, spam_status, post_id))
    return get_post(post_id)


def delete_post(post_id: int) -> bool:
    """Delete the post (and, by ON DELETE CASCADE, its likes)."""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM post WHERE id = ?", (post_id,))
    return cursor.rowcount > 0
