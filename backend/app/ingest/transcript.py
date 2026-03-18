from __future__ import annotations

from .base import IngestModule, IngestResult
from ..utils.text import clean_text


class TranscriptIngest(IngestModule):
    type = "transcript"

    def process(self, *, text: str, title: str | None = None, url: str | None = None) -> IngestResult:
        cleaned = clean_text(text)
        return IngestResult(text=cleaned, title=title)
