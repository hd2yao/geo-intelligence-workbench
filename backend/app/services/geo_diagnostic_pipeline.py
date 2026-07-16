from __future__ import annotations

from collections import defaultdict

from app.core.analyze import analyze_capture
from app.core.claim_evidence import assess_claim_against_source, extract_answer_claims
from app.core.contracts import BrandInput, CaptureEnvelope, CompetitorCandidate
from app.core.diagnosis import aggregate_source_influence, generate_diagnostic_issues
from app.core.diagnostic_contracts import SourceDocument
from app.core.diagnostic_report import (
    build_diagnostic_report,
    render_diagnostic_markdown,
)
from app.core.opportunities import plan_content_opportunities
from app.core.source_intelligence import (
    build_source_documents,
    canonicalize_url,
    observations_from_captures,
    summarize_source_observations,
)


def _merge_source_documents(
    captures: list[CaptureEnvelope],
    supplied: list[SourceDocument],
) -> tuple[list, list[SourceDocument]]:
    observations = observations_from_captures(captures)
    generated = build_source_documents(observations)
    by_url = {document.canonical_url: document for document in generated}
    for document in sorted(supplied, key=lambda item: item.page_id):
        canonical_url = canonicalize_url(document.canonical_url)
        by_url[canonical_url] = document.model_copy(
            update={
                "canonical_url": canonical_url,
                "domain": document.domain.lower().removeprefix("www."),
            }
        )
    return observations, [by_url[url] for url in sorted(by_url)]


def run_diagnostic_pipeline(
    *,
    brand: BrandInput,
    competitors: list[CompetitorCandidate],
    captures: list[CaptureEnvelope],
    source_documents: list[SourceDocument],
    retest_repetitions: int,
) -> dict[str, object]:
    sample_keys = [capture.sample_key for capture in captures]
    if len(sample_keys) != len(set(sample_keys)):
        raise ValueError("sample_key 必须唯一")

    analyses = [analyze_capture(capture, brand, competitors) for capture in captures]
    observations, documents = _merge_source_documents(captures, source_documents)
    competitor_names = [competitor.name for competitor in competitors]
    claims = [
        claim
        for capture in captures
        if capture.status == "valid"
        for claim in extract_answer_claims(
            capture,
            brand_name=brand.name,
            brand_aliases=brand.aliases,
            competitors=competitor_names,
        )
    ]

    document_by_url = {document.canonical_url: document for document in documents}
    observations_by_sample: dict[str, list] = defaultdict(list)
    for observation in observations:
        observations_by_sample[observation.sample_key].append(observation)

    assessments = []
    for claim in claims:
        sample_observations = observations_by_sample.get(claim.sample_key, [])
        if not claim.citation_orders:
            continue
        linked_observations = [
            observation
            for observation in sample_observations
            if observation.citation_order in claim.citation_orders
        ]
        observation_ids_by_page: dict[str, list[str]] = defaultdict(list)
        document_by_page: dict[str, SourceDocument] = {}
        for observation in linked_observations:
            document = document_by_url.get(canonicalize_url(observation.url))
            if document is None:
                continue
            document_by_page[document.page_id] = document
            observation_ids_by_page[document.page_id].append(observation.observation_id)
        for page_id in sorted(document_by_page):
            assessment = assess_claim_against_source(claim, document_by_page[page_id])
            assessments.append(
                assessment.model_copy(
                    update={
                        "citation_observation_ids": sorted(
                            set(observation_ids_by_page[page_id])
                        ),
                        "linkage_method": "explicit_marker",
                    }
                )
            )

    influences = aggregate_source_influence(
        observations=observations,
        documents=documents,
        claims=claims,
        assessments=assessments,
    )
    issues = generate_diagnostic_issues(
        captures=captures,
        analyses=analyses,
        observations=observations,
        documents=documents,
        claims=claims,
        assessments=assessments,
        influences=influences,
    )
    platforms = sorted({capture.platform for capture in captures})
    opportunities = plan_content_opportunities(
        issues=issues,
        claims=claims,
        documents=documents,
        platforms=platforms,
        repetitions=retest_repetitions,
    )
    source_summary = summarize_source_observations(observations)
    observed_urls = {canonicalize_url(item.url) for item in observations}
    observed_documents = [
        document for document in documents if document.canonical_url in observed_urls
    ]
    publishers = sorted({document.publisher for document in observed_documents})
    source_summary = source_summary.model_copy(
        update={
            "publishers": publishers,
            "unique_publisher_count": len(publishers),
        }
    )
    report = build_diagnostic_report(
        brand=brand,
        captures=captures,
        analyses=analyses,
        competitors=competitors,
        observations=observations,
        documents=documents,
        source_summary=source_summary,
        claims=claims,
        assessments=assessments,
        issues=issues,
        opportunities=opportunities,
    )
    markdown = render_diagnostic_markdown(
        report=report,
        issues=issues,
        opportunities=opportunities,
        assessments=assessments,
        influences=influences,
        claims=claims,
        documents=documents,
    )
    return {
        "analyses": analyses,
        "observations": observations,
        "source_documents": documents,
        "source_summary": source_summary,
        "claims": claims,
        "assessments": assessments,
        "source_influence": influences,
        "issues": issues,
        "opportunities": opportunities,
        "report": report,
        "markdown": markdown,
    }
