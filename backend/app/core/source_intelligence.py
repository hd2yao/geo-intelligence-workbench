from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.core.diagnostic_contracts import (
    CitationObservation,
    SourceDocument,
    SourceObservationSummary,
)
from app.core.contracts import CaptureEnvelope


_TRACKING_QUERY_KEYS = {
    "spm",
    "from",
    "from_source",
    "source",
    "ref",
    "referrer",
    "fbclid",
    "gclid",
    "msclkid",
}


def canonicalize_url(url: str) -> str:
    """Return a stable public-page URL without fragments or tracking parameters."""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    hostname = (parts.hostname or "").lower().rstrip(".")
    if scheme not in {"http", "https"} or not hostname:
        raise ValueError(f"仅支持带域名的 HTTP(S) URL: {url}")

    port = parts.port
    default_port = (scheme == "https" and port == 443) or (scheme == "http" and port == 80)
    netloc = hostname if port is None or default_port else f"{hostname}:{port}"

    path = parts.path or "/"
    while "//" in path:
        path = path.replace("//", "/")
    if path != "/":
        path = path.rstrip("/")

    query_items = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        normalized_key = key.lower()
        if normalized_key.startswith("utm_") or normalized_key in _TRACKING_QUERY_KEYS:
            continue
        query_items.append((key, value))
    query_items.sort(key=lambda item: (item[0], item[1]))

    return urlunsplit((scheme, netloc, path, urlencode(query_items, doseq=True), ""))


def page_id_for_url(canonical_url: str) -> str:
    digest = sha256(canonical_url.encode("utf-8")).hexdigest()[:20]
    return f"page-{digest}"


def domain_for_url(url: str) -> str:
    hostname = (urlsplit(url).hostname or "").lower().rstrip(".")
    if hostname.startswith("www."):
        return hostname[4:]
    return hostname


def _best_text(values: list[str]) -> str:
    candidates = {value.strip() for value in values if value.strip()}
    if not candidates:
        return ""
    return sorted(candidates, key=lambda value: (-len(value), value))[0]


def _publisher_for_observations(
    observations: list[CitationObservation], domain: str
) -> str:
    publisher = _best_text([item.publisher for item in observations])
    return publisher or domain


def build_source_documents(
    observations: list[CitationObservation],
) -> list[SourceDocument]:
    grouped: dict[str, list[CitationObservation]] = defaultdict(list)
    for observation in observations:
        grouped[canonicalize_url(observation.url)].append(observation)

    documents: list[SourceDocument] = []
    for canonical_url in sorted(grouped):
        group = grouped[canonical_url]
        domain = domain_for_url(canonical_url)
        snippet = _best_text([item.visible_snippet for item in group])
        documents.append(
            SourceDocument(
                page_id=page_id_for_url(canonical_url),
                url=canonical_url,
                canonical_url=canonical_url,
                domain=domain,
                publisher=_publisher_for_observations(group, domain),
                title=_best_text([item.title for item in group]),
                access_status="pending",
                evidence_scope="visible_snippet" if snippet else "metadata_only",
                visible_snippet=snippet,
            )
        )
    return documents


def summarize_source_observations(
    observations: list[CitationObservation],
) -> SourceObservationSummary:
    canonical_urls = sorted({canonicalize_url(item.url) for item in observations})
    documents = build_source_documents(observations)
    domains = sorted({document.domain for document in documents})
    publishers = sorted({document.publisher for document in documents})
    return SourceObservationSummary(
        citation_occurrence_count=len(observations),
        unique_raw_url_count=len({item.url.strip() for item in observations}),
        unique_url_count=len(canonical_urls),
        unique_domain_count=len(domains),
        unique_publisher_count=len(publishers),
        canonical_urls=canonical_urls,
        domains=domains,
        publishers=publishers,
    )


def observations_from_captures(
    captures: list[CaptureEnvelope],
) -> list[CitationObservation]:
    observations: list[CitationObservation] = []
    for capture in sorted(captures, key=lambda item: item.sample_key):
        for index, citation in enumerate(capture.citations, start=1):
            material = (
                f"{capture.sample_key}|{index}|{citation.order}|"
                f"{canonicalize_url(citation.url)}"
            )
            observation_id = f"observation-{sha256(material.encode('utf-8')).hexdigest()[:20]}"
            observations.append(
                CitationObservation(
                    observation_id=observation_id,
                    sample_key=capture.sample_key,
                    prompt_key=capture.prompt_key,
                    platform=capture.platform,
                    repetition=capture.repetition,
                    citation_order=citation.order,
                    url=citation.url,
                    title=citation.title,
                    visible_snippet=citation.visible_snippet,
                    observed_at=capture.captured_at,
                )
            )
    return observations
