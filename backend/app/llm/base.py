from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class LLMResponse:
    text: str
    sources: List[str]


class LLMProvider:
    name: str

    def generate(self, *, system: str, messages: List[str]) -> LLMResponse:
        raise NotImplementedError
