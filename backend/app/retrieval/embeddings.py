"""Embedding service supporting BGE-small-en-v1.5 (SentenceTransformers) and deterministic hash fallback."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import List, Optional

from app.config import Settings

logger = logging.getLogger(__name__)
TOKEN_RE = re.compile(r"[a-z0-9]+")


class EmbeddingService:
    """Generates normalized dense semantic vectors for facts and queries."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or Settings()
        self.dimension = self._settings.embedding_dimension
        self._model = None

        if self._settings.embedding_backend == "sentence_transformers":
            try:  # pragma: no cover - downloads model weights on first run
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self._settings.embedding_model)
                dim = self._model.get_sentence_embedding_dimension()
                if dim:
                    self.dimension = int(dim)
            except Exception as exc:
                logger.warning(
                    "Could not load SentenceTransformer '%s'; falling back to deterministic hash embeddings: %s",
                    self._settings.embedding_model,
                    exc,
                )
                self._model = None

    @property
    def backend_name(self) -> str:
        return self._settings.embedding_model if self._model is not None else f"hash-{self.dimension}d"

    def embed(self, text: str) -> List[float]:
        """Return a unit-normalized embedding vector for `text`."""
        if self._model is not None:  # pragma: no cover
            vec = self._model.encode(text, normalize_embeddings=True)
            return [float(x) for x in vec]
        return self._hash_embed(text)

    def _hash_embed(self, text: str) -> List[float]:
        """Deterministic feature-hashing embedding over unigrams and bigrams."""
        vec = [0.0] * self.dimension
        tokens = TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec

        features = list(tokens)
        features.extend(f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1))

        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, "little")
            idx = val % self.dimension
            sign = 1.0 if (val >> 63) == 0 else -1.0
            vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [round(v / norm, 6) for v in vec]
        return vec
