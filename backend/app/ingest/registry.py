from __future__ import annotations

from typing import Dict

from .base import IngestModule
from .doc import DocIngest
from .transcript import TranscriptIngest
from .url import UrlIngest


def build_registry() -> Dict[str, IngestModule]:
    modules = [UrlIngest(), DocIngest(), TranscriptIngest()]
    return {m.type: m for m in modules}
