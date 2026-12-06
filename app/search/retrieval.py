"""Pure retrieval: cosine similarity and deterministic top-k in NumPy.

No HTTP, no SQLite, no model loading. Functions receive vectors and return
ordered results, so they can be tested with tiny hand-made arrays.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ScoredId:
    post_id: int
    score: float


def cosine_similarity(query_vector: np.ndarray, corpus_vectors: np.ndarray) -> np.ndarray:
    """Return one cosine score per row of corpus_vectors.

    A zero vector (query or row) has no direction, so its score is 0.0
    instead of NaN or infinity.
    """
    query = np.asarray(query_vector, dtype=np.float64)
    corpus = np.asarray(corpus_vectors, dtype=np.float64)
    if corpus.size == 0:
        return np.zeros(0, dtype=np.float64)
    denominators = np.linalg.norm(corpus, axis=1) * np.linalg.norm(query)
    dots = corpus @ query
    scores = np.zeros(corpus.shape[0], dtype=np.float64)
    nonzero = denominators > 0
    scores[nonzero] = dots[nonzero] / denominators[nonzero]
    return scores


def top_k(
    query_vector: np.ndarray,
    corpus_vectors: np.ndarray,
    post_ids: np.ndarray,
    k: int,
) -> list[ScoredId]:
    """Return up to k results ordered by score descending, then post_id ascending."""
    if k <= 0 or len(post_ids) == 0:
        return []
    scores = cosine_similarity(query_vector, corpus_vectors)
    ids = np.asarray(post_ids)
    # np.lexsort sorts by the last key first: primary -score, secondary post_id.
    order = np.lexsort((ids, -scores))[:k]
    return [ScoredId(post_id=int(ids[i]), score=float(scores[i])) for i in order]
