"""Repository boundary for the data the feed needs: users, follows and likes."""
from app.db.database import get_connection


def user_exists(user_id: int) -> bool:
    with get_connection() as conn:
        row = conn.execute("SELECT 1 FROM user WHERE id = ?", (user_id,)).fetchone()
    return row is not None


def list_followed_ids(user_id: int) -> set[int]:
    """Ids of the users that `user_id` follows."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT followee_id FROM follow WHERE follower_id = ?", (user_id,)
        ).fetchall()
    return {row["followee_id"] for row in rows}


def list_liked_post_ids(user_id: int) -> set[int]:
    """Ids of the posts that `user_id` already liked."""
    with get_connection() as conn:
        rows = conn.execute(
            'SELECT post_id FROM "like" WHERE user_id = ?', (user_id,)
        ).fetchall()
    return {row["post_id"] for row in rows}


def count_likes_per_post() -> dict[int, int]:
    """post_id -> number of likes (posts without likes are left out)."""
    with get_connection() as conn:
        rows = conn.execute(
            'SELECT post_id, COUNT(*) AS n FROM "like" GROUP BY post_id'
        ).fetchall()
    return {row["post_id"]: row["n"] for row in rows}


def list_likes() -> list[tuple[int, int, str]]:
    """Every like as (user_id, post_id, created_at), oldest first."""
    with get_connection() as conn:
        rows = conn.execute(
            'SELECT user_id, post_id, created_at FROM "like" ORDER BY created_at, user_id, post_id'
        ).fetchall()
    return [(row["user_id"], row["post_id"], row["created_at"]) for row in rows]
