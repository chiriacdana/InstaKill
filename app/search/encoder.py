"""Encoder adapter: the only place that loads the pretrained model.

The rest of the app depends on the TextEncoder protocol, not on
sentence-transformers directly.
"""
from typing import Protocol

import numpy as np

DEFAULT_MODEL_NAME = "all-MiniLM-L6-v2"


class TextEncoder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray:
        """Return one float vector (row) per text."""
        ...


class SentenceTransformerEncoder:
    """Wraps a compact pretrained sentence-transformers model, running on CPU."""

    def __init__(self, model_name: str = DEFAULT_MODEL_NAME) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name, device="cpu")

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)
