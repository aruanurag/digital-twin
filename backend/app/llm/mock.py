from __future__ import annotations

from .base import LLMProvider, LLMResponse


class MockLLM(LLMProvider):
    name = "mock"

    def generate(self, *, system: str, messages: list[str]) -> LLMResponse:
        content = messages[-1] if messages else ""
        return LLMResponse(
            text=f"(mock) I read the provided context and your question: {content}",
            sources=[],
        )
