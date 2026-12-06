"""Repository boundary for follows and likes: all the SQL about the follow and "like" tables."""
import sqlite3
from datetime import datetime

from app.db.database import get_connection


def add_follow(follower_id: int, followee_id: int) -> bool:
    """Store the follow. Returns False if it already existed."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO follow (follower_id, followee_id) VALUES (?, ?)",
            (follower_id, followee_id),
        )
    return cursor.rowcount > 0


def remove_follow(follower_id: int, followee_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM follow WHERE follower_id = ? AND followee_id = ?",
            (follower_id, followee_id),
        )
    return cursor.rowcount > 0


def list_following(user_id: int) -> list[sqlite3.Row]:
    """The users that `user_id` follows: rows with id, username, followed_at."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT u.id, u.username, f.created_at AS followed_at FROM follow f "
            "JOIN user u ON u.id = f.followee_id WHERE f.follower_id = ? ORDER BY u.id",
            (user_id,),
        ).fetchall()


def list_followers(user_id: int) -> list[sqlite3.Row]:
    """The users who follow `user_id`: rows with id, username, followed_at."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT u.id, u.username, f.created_at AS followed_at FROM follow f "
            "JOIN user u ON u.id = f.follower_id WHERE f.followee_id = ? ORDER BY u.id",
            (user_id,),
        ).fetchall()


def add_like(user_id: int, post_id: int) -> bool:
    """Store the like (created_at is set by the database). Returns False if it already existed."""
    with get_connection() as conn:
        cursor = conn.execute(
            'INSERT OR IGNORE INTO "like" (user_id, post_id) VALUES (?, ?)', (user_id, post_id)
        )
    return cursor.rowcount > 0


def get_like_time(user_id: int, post_id: int) -> datetime | None:
    with get_connection() as conn:
        row = conn.execute(
            'SELECT created_at FROM "like" WHERE user_id = ? AND post_id = ?', (user_id, post_id)
        ).fetchone()
    return datetime.fromisoformat(row["created_at"]) if row else None


def remove_like(user_id: int, post_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            'DELETE FROM "like" WHERE user_id = ? AND post_id = ?', (user_id, post_id)
        )
    return cursor.rowcount > 0
