from __future__ import annotations

from typing import List

from .provider import EmbeddingProvider

DIM = 64


def _hash(token: str) -> int:
    h = 2166136261
    for ch in token:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _normalize(vec: List[float]) -> List[float]:
    total = sum(v * v for v in vec) ** 0.5
    if total == 0:
        return vec
    return [v / total for v in vec]


class LocalHashEmbedding(EmbeddingProvider):
    name = "local-hash"
    dim = DIM

    def embed_document(self, text: str) -> List[float]:
        vec = [0.0] * DIM
        tokens = (
            text.lower()
            .replace("\n", " ")
            .replace("\r", " ")
            .split()
        )
        for tok in tokens:
            idx = _hash(tok) % DIM
            vec[idx] += 1.0
        return _normalize(vec)

    def embed_query(self, text: str) -> List[float]:
        return self.embed_document(text)
