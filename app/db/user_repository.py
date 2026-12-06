"""Repository boundary for users: all the SQL about the user table."""
import sqlite3

from app.db.database import get_connection
from app.domain.models import User

_COLUMNS = "id, username, created_at"


class DuplicateUsernameError(ValueError):
    """Raised when a username is already taken."""


def create_user(username: str) -> User:
    try:
        with get_connection() as conn:
            cursor = conn.execute("INSERT INTO user (username) VALUES (?)", (username,))
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM user WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
    except sqlite3.IntegrityError as error:
        raise DuplicateUsernameError(username) from error
    return User(**dict(row))


def get_user(user_id: int) -> User | None:
    with get_connection() as conn:
        row = conn.execute(f"SELECT {_COLUMNS} FROM user WHERE id = ?", (user_id,)).fetchone()
    return User(**dict(row)) if row else None


def list_users(limit: int, offset: int) -> list[User]:
    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT {_COLUMNS} FROM user ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
        ).fetchall()
    return [User(**dict(row)) for row in rows]


def update_username(user_id: int, username: str) -> User | None:
    try:
        with get_connection() as conn:
            conn.execute("UPDATE user SET username = ? WHERE id = ?", (username, user_id))
    except sqlite3.IntegrityError as error:
        raise DuplicateUsernameError(username) from error
    return get_user(user_id)


def delete_user(user_id: int) -> bool:
    """Delete the user (and, by ON DELETE CASCADE, their posts, follows and likes)."""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM user WHERE id = ?", (user_id,))
    return cursor.rowcount > 0
