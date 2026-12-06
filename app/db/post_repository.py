"""Repository boundary for reading posts from SQLite."""
from app.db.database import get_connection
from app.domain.models import Post


def list_posts() -> list[Post]:
    """Return every stored post as a domain Post, ordered by id."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, user_id, content, created_at FROM post ORDER BY id"
        ).fetchall()
    return [Post(**dict(row)) for row in rows]
