from __future__ import annotations

from typing import Iterable, List


def clean_text(text: str) -> str:
    return " ".join(text.replace("\t", " ").split())


def chunk_text(text: str, size: int = 800, overlap: int = 200) -> List[str]:
    if size <= 0:
        return [text]
    chunks: List[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + size, length)
        chunks.append(text[start:end])
        if end == length:
            break
        start = max(0, end - overlap)
    return chunks


def take_first(texts: Iterable[str], limit: int) -> str:
    out = []
    count = 0
    for t in texts:
        if count >= limit:
            break
        out.append(t)
        count += 1
    return "\n\n".join(out)
