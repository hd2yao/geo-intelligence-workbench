from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit

from app.core.contracts import CitationRecord
from app.core.research import canonicalize_url


def normalize_text(text: str) -> str:
    value = unicodedata.normalize("NFKC", text)
    value = value.replace("\u200b", "").replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", value).strip()


def normalize_citations(citations: list[CitationRecord]) -> tuple[list[str], list[str]]:
    urls: list[str] = []
    domains: list[str] = []
    seen: set[str] = set()
    for citation in sorted(citations, key=lambda item: item.order):
        canonical = canonicalize_url(citation.url)
        if canonical in seen:
            continue
        seen.add(canonical)
        urls.append(canonical)
        domain = (urlsplit(canonical).hostname or "").lower()
        if domain and domain not in domains:
            domains.append(domain)
    return urls, domains
