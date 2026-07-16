from __future__ import annotations

from collections import defaultdict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.core.contracts import (
    CompetitorCandidate,
    FactCandidate,
    ResearchGap,
    SourceRecord,
)


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    hostname = (parts.hostname or "").lower()
    port = parts.port
    if port and not ((scheme == "https" and port == 443) or (scheme == "http" and port == 80)):
        hostname = f"{hostname}:{port}"
    path = parts.path or "/"
    if path != "/":
        path = path.rstrip("/")
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return urlunsplit((scheme, hostname, path, query, ""))


def unique_sources(sources: list[SourceRecord]) -> list[SourceRecord]:
    result: list[SourceRecord] = []
    seen: set[str] = set()
    for source in sources:
        key = canonicalize_url(source.url)
        if key in seen:
            continue
        seen.add(key)
        result.append(source)
    return result


def detect_fact_conflicts(
    facts: list[FactCandidate],
) -> tuple[list[FactCandidate], list[ResearchGap]]:
    grouped: dict[str, list[FactCandidate]] = defaultdict(list)
    for fact in facts:
        key = f"{fact.subject.strip()}::{fact.predicate.strip()}"
        grouped[key].append(fact)

    reviewed: list[FactCandidate] = []
    gaps: list[ResearchGap] = []
    for key, group in grouped.items():
        values = {fact.value.strip() for fact in group}
        if len(values) <= 1:
            reviewed.extend(group)
            continue
        reviewed.extend(fact.model_copy(update={"status": "conflicted"}) for fact in group)
        gaps.append(
            ResearchGap(
                gap_type="fact_conflict",
                detail=f"同一事实存在 {len(values)} 个不同值，需要人工确认。",
                fact_keys=[key],
                source_ids=sorted({source_id for fact in group for source_id in fact.source_ids}),
            )
        )
    return reviewed, gaps


def confirmed_direct_competitors(
    candidates: list[CompetitorCandidate],
) -> list[CompetitorCandidate]:
    return [
        item
        for item in candidates
        if item.review_status == "confirmed" and item.relationship == "direct"
    ]


def rank_competitor_candidates(
    candidates: list[CompetitorCandidate],
) -> list[CompetitorCandidate]:
    ranked = []
    for item in candidates:
        score = (
            0.35 * item.ai_answer_overlap
            + 0.25 * item.search_overlap
            + 0.20 * item.semantic_similarity
            + 0.10 * item.market_overlap
            + 0.10 * item.source_diversity
        )
        ranked.append(item.model_copy(update={"candidate_score": round(score, 3)}))
    return sorted(ranked, key=lambda item: (-item.candidate_score, item.name.casefold()))

