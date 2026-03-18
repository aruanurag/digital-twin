from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IngestResult:
    text: str
    title: str | None = None


class IngestModule:
    type: str

    def process(self, *, text: str, title: str | None = None, url: str | None = None) -> IngestResult:
        raise NotImplementedError
