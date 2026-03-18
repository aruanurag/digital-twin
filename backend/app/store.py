from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List


def now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


@dataclass
class Twin:
    id: str
    name: str
    description: str | None
    created_at: str
    owner_id: str | None = None
    twin_type: str | None = None


@dataclass
class Source:
    id: str
    twin_id: str
    type: str
    title: str | None
    url: str | None
    text: str
    created_at: str


@dataclass
class Chunk:
    id: str
    twin_id: str
    source_id: str
    text: str
    embedding: List[float]


@dataclass
class ChatMessage:
    role: str
    content: str
    created_at: str


@dataclass
class Store:
    twins: Dict[str, Twin] = field(default_factory=dict)
    sources: Dict[str, Source] = field(default_factory=dict)
    chunks: Dict[str, Chunk] = field(default_factory=dict)
    chats: Dict[str, List[ChatMessage]] = field(default_factory=dict)


store = Store()
