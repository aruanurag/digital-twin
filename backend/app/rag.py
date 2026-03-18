from __future__ import annotations

from typing import List, Tuple

from .embeddings.provider import EmbeddingProvider
from .store import Chunk


def cosine(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))

def _tokenize(text: str) -> List[str]:
    return [t for t in "".join(ch if ch.isalnum() else " " for ch in text.lower()).split() if t]

def _lexical_score(text: str, query_tokens: List[str]) -> float:
    if not query_tokens:
        return 0.0
    hay = set(_tokenize(text))
    if not hay:
        return 0.0
    hits = sum(1 for t in query_tokens if t in hay)
    return hits / max(len(query_tokens), 1)


def search(
    chunks: List[Chunk],
    query: str,
    *,
    embedder: EmbeddingProvider,
    top_k: int = 5,
) -> List[Tuple[Chunk, float]]:
    query_tokens = _tokenize(query)
    qvec = embedder.embed_query(query)
    scored = []
    for c in chunks:
        cos = cosine(c.embedding, qvec)
        lex = _lexical_score(c.text, query_tokens)
        if cos == 0.0 and lex > 0.0:
            score = lex
        else:
            score = 0.7 * cos + 0.3 * lex
        scored.append((c, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]
