from __future__ import annotations

from random import Random

from app.core.diagnostic_contracts import CitationObservation
from app.core.source_intelligence import (
    build_source_documents,
    canonicalize_url,
    summarize_source_observations,
)


def _nio_sized_observations() -> list[CitationObservation]:
    observations: list[CitationObservation] = []
    for occurrence in range(199):
        page_index = occurrence % 78
        domain_index = page_index % 32
        suffix = "/" if occurrence % 2 else ""
        tracking = (
            f"?utm_source=deepseek&spm={occurrence}#answer"
            if occurrence % 3 == 0
            else ""
        )
        observations.append(
            CitationObservation(
                observation_id=f"obs-{occurrence:03d}",
                sample_key=f"sample-{occurrence % 20:02d}",
                prompt_key=f"q{occurrence % 4 + 1:02d}",
                platform="DeepSeek",
                repetition=occurrence % 5 + 1,
                citation_order=occurrence % 12 + 1,
                url=(
                    f"https://www.publisher{domain_index}.example/"
                    f"article/{page_index}{suffix}{tracking}"
                ),
                title=f"页面 {page_index}",
                publisher=f"发布主体 {domain_index}",
                visible_snippet=f"可见摘要 {page_index}",
            )
        )
    return observations


def test_canonicalize_url_removes_tracking_fragment_and_default_port() -> None:
    raw = "HTTPS://Example.COM:443/report/?utm_source=ai&b=2&a=1#part"

    assert canonicalize_url(raw) == "https://example.com/report?a=1&b=2"


def test_observation_summary_keeps_occurrence_page_domain_and_publisher_counts_separate() -> None:
    observations = _nio_sized_observations()

    summary = summarize_source_observations(observations)
    documents = build_source_documents(observations)

    assert summary.citation_occurrence_count == 199
    assert summary.unique_raw_url_count > summary.unique_url_count
    assert summary.unique_url_count == 78
    assert summary.unique_domain_count == 32
    assert summary.unique_publisher_count == 32
    assert len(documents) == 78
    assert all(document.page_id.startswith("page-") for document in documents)


def test_source_summary_is_deterministic_when_input_order_changes() -> None:
    observations = _nio_sized_observations()
    shuffled = observations.copy()
    Random(20260716).shuffle(shuffled)

    assert summarize_source_observations(observations) == summarize_source_observations(shuffled)
    assert build_source_documents(observations) == build_source_documents(shuffled)
