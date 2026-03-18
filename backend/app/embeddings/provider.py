from __future__ import annotations

from typing import List, Protocol


class EmbeddingProvider(Protocol):
    name: str
    dim: int

    def embed_document(self, text: str) -> List[float]:
        ...

    def embed_query(self, text: str) -> List[float]:
        ...
