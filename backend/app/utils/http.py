from __future__ import annotations

from typing import Optional, Tuple

import requests
from bs4 import BeautifulSoup


DEFAULT_UA = "Mozilla/5.0 (compatible; DigitalTwinBot/0.1)"


def fetch_url_text(url: str, *, timeout: int = 15) -> str:
    resp = requests.get(url, headers={"User-Agent": DEFAULT_UA}, timeout=timeout)
    resp.raise_for_status()
    html = resp.text
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(" ")
    return " ".join(text.split())


def fetch_url_content(url: str, *, timeout: int = 15) -> Tuple[str, Optional[str]]:
    resp = requests.get(url, headers={"User-Agent": DEFAULT_UA}, timeout=timeout)
    resp.raise_for_status()
    html = resp.text
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else None
    text = soup.get_text(" ")
    return " ".join(text.split()), title
