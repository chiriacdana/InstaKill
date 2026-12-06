"""Application service for semantic search over posts.

Builds a small in-memory index (post vectors) once, then answers queries.
It contains no HTTP handling and no SQLite calls: posts come in as domain
models and vectors come from a TextEncoder adapter.
"""
from dataclasses import dataclass

import numpy as np

from app.domain.models import Post
from app.search.encoder import TextEncoder
from app.search.retrieval import top_k


@dataclass(frozen=True)
class SearchHit:
    post_id: int
    user_id: int
    content: str
    score: float


class SearchIndex:
    def __init__(self, posts: list[Post], encoder: TextEncoder) -> None:
        self._encoder = encoder
        self._posts = {post.id: post for post in posts}
        self._post_ids = np.array([post.id for post in posts], dtype=np.int64)
        self._vectors = encoder.encode([post.content for post in posts])

    def __len__(self) -> int:
        return len(self._post_ids)

    def search(self, query: str, limit: int) -> list[SearchHit]:
        if len(self) == 0:
            return []
        query_vector = self._encoder.encode([query])[0]
        hits = []
        for scored in top_k(query_vector, self._vectors, self._post_ids, limit):
            post = self._posts[scored.post_id]
            hits.append(
                SearchHit(
                    post_id=scored.post_id,
                    user_id=post.user_id,
                    content=post.content,
                    score=scored.score,
                )
            )
        return hits
