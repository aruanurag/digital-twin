from __future__ import annotations

from .base import IngestModule, IngestResult
from ..utils.http import fetch_url_content
from ..utils.text import clean_text


class UrlIngest(IngestModule):
    type = "url"

    def process(self, *, text: str, title: str | None = None, url: str | None = None) -> IngestResult:
        if not text.strip() and url:
            fetched_text, fetched_title = fetch_url_content(url)
            cleaned = clean_text(fetched_text)
            return IngestResult(text=cleaned, title=title or fetched_title or url)

        cleaned = clean_text(text)
        return IngestResult(text=cleaned, title=title or url)
