from __future__ import annotations

import re

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    SampleAnalysis,
)
from app.core.normalize import normalize_citations, normalize_text


def _is_latin_term(value: str) -> bool:
    return bool(value) and all(ord(char) < 128 for char in value)


def _find_term(text: str, term: str) -> list[re.Match[str]]:
    if not term.strip():
        return []
    escaped = re.escape(term.strip())
    pattern = rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])" if _is_latin_term(term) else escaped
    return list(re.finditer(pattern, text, flags=re.IGNORECASE))


def _entity_mentions(text: str, names: list[str]) -> int:
    return sum(len(_find_term(text, name)) for name in dict.fromkeys(name for name in names if name))


def _first_entity_position(text: str, names: list[str]) -> int | None:
    positions = [
        match.start()
        for name in dict.fromkeys(name for name in names if name)
        for match in _find_term(text, name)[:1]
    ]
    return min(positions) if positions else None


def _ranked_lines(text: str) -> list[tuple[int, str]]:
    ranked: list[tuple[int, str]] = []
    bullet_rank = 0
    for line in text.splitlines():
        value = line.strip()
        if not value:
            continue
        numbered = re.match(r"^(\d{1,2})\s*[\.、\)）:]\s*(.+)$", value)
        if numbered:
            ranked.append((int(numbered.group(1)), numbered.group(2)))
            continue
        bullet = re.match(r"^[-*•]\s+(.+)$", value)
        if bullet:
            bullet_rank += 1
            ranked.append((bullet_rank, bullet.group(1)))
    return ranked


def _first_rank(ranked_lines: list[tuple[int, str]], names: list[str]) -> int | None:
    ranks = [
        rank
        for rank, line in ranked_lines
        if any(_find_term(line, name) for name in names if name)
    ]
    return min(ranks) if ranks else None


def analyze_capture(
    capture: CaptureEnvelope,
    brand: BrandInput,
    competitors: list[CompetitorCandidate],
) -> SampleAnalysis:
    if capture.status != "valid":
        return SampleAnalysis(
            sample_key=capture.sample_key,
            eligible=False,
            brand_mentioned=None,
            recommended=None,
            search_observed=capture.search_observed,
            quality_flags=[capture.status],
        )

    answer = normalize_text(capture.raw_answer)
    brand_names = [brand.name, *brand.aliases]
    brand_mentions = _entity_mentions(answer, brand_names)
    ranked = _ranked_lines(answer)
    brand_rank = _first_rank(ranked, brand_names)
    recommended = brand_rank is not None or any(
        _find_term(answer, cue)
        for cue in (f"推荐{brand.name}", f"建议选择{brand.name}", f"优先考虑{brand.name}")
    )

    competitor_mentions: dict[str, int] = {}
    competitor_ranks: dict[str, int] = {}
    entity_positions: list[tuple[int, str]] = []
    brand_position = _first_entity_position(answer, brand_names)
    if brand_position is not None:
        entity_positions.append((brand_position, brand.name))
    for competitor in competitors:
        names = [competitor.name, *competitor.aliases]
        count = _entity_mentions(answer, names)
        if count:
            competitor_mentions[competitor.name] = count
        rank = _first_rank(ranked, names)
        if rank is not None:
            competitor_ranks[competitor.name] = rank
        mention_position = _first_entity_position(answer, names)
        if mention_position is not None:
            entity_positions.append((mention_position, competitor.name))

    entity_positions.sort(key=lambda item: (item[0], item[1]))
    mention_order_ranks = {
        name: index for index, (_, name) in enumerate(entity_positions, start=1)
    }
    brand_mention_order_rank = mention_order_ranks.get(brand.name)

    citation_urls, citation_domains = normalize_citations(capture.citations)
    mentioned = brand_mentions > 0
    return SampleAnalysis(
        sample_key=capture.sample_key,
        eligible=True,
        brand_mentioned=mentioned,
        brand_mentions=brand_mentions,
        brand_rank=brand_rank,
        brand_mention_order_rank=brand_mention_order_rank,
        has_ranked_list=bool(ranked),
        top1=brand_rank == 1 if brand_rank is not None else False,
        top3=brand_rank <= 3 if brand_rank is not None else False,
        top5=brand_rank <= 5 if brand_rank is not None else False,
        mention_order_top1=(
            brand_mention_order_rank == 1 if brand_mention_order_rank is not None else False
        ),
        mention_order_top3=(
            brand_mention_order_rank <= 3 if brand_mention_order_rank is not None else False
        ),
        mention_order_top5=(
            brand_mention_order_rank <= 5 if brand_mention_order_rank is not None else False
        ),
        recommended=recommended,
        competitor_mentions=competitor_mentions,
        competitor_ranks=competitor_ranks,
        competitor_mention_order_ranks={
            name: rank
            for name, rank in mention_order_ranks.items()
            if name != brand.name
        },
        citation_count=len(citation_urls),
        citation_domains=citation_domains,
        canonical_citation_urls=citation_urls,
        search_observed=capture.search_observed,
        quality_flags=[] if answer else ["empty_answer"],
    )
