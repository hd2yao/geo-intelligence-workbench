from __future__ import annotations

from app.core.analyze import analyze_capture
from app.core.claim_evidence import assess_claim_against_source, extract_answer_claims
from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CitationRecord,
    CompetitorCandidate,
    GeoDataSource,
)
from app.core.diagnosis import aggregate_source_influence, generate_diagnostic_issues
from app.core.diagnostic_contracts import CitationObservation, SourceDocument


BRAND = BrandInput(
    name="蔚来",
    aliases=["NIO"],
    website="https://www.nio.cn",
    market="中国大陆",
    language="zh-CN",
)
COMPETITOR = CompetitorCandidate(
    name="问界",
    aliases=["AITO"],
    origin="observed",
    relationship="direct",
    review_status="confirmed",
)


def _capture(index: int, answer: str) -> CaptureEnvelope:
    return CaptureEnvelope(
        sample_key=f"q01-r{index:02d}",
        prompt_key="q01",
        prompt="豪华新能源 SUV 品牌推荐",
        platform="DeepSeek",
        data_source=GeoDataSource.REFERENCE_IMPORT,
        repetition=index,
        status="valid",
        raw_answer=answer,
        search_requested=True,
        search_observed=True,
        citations=[
            CitationRecord(
                title="豪华新能源 SUV 购买指南",
                url=f"https://media.example.com/guide/{index % 2}",
                visible_snippet="购车时可综合考虑空间、补能和价格。",
                order=1,
            )
        ],
    )


def _corpus() -> tuple:
    captures = [
        _capture(1, "1. 问界：增程补能便利。\n4. 蔚来：支持换电服务，售价 33.8 万元。"),
        _capture(2, "1. 问界：适合家庭用户。\n2. 理想汽车：空间表现突出。"),
        _capture(3, "1. 问界：销量领先。\n4. 蔚来：支持换电服务，售价 33.8 万元。"),
        _capture(4, "1. 问界：价格更低。\n2. 理想汽车：适合家庭用户。"),
    ]
    analyses = [analyze_capture(item, BRAND, [COMPETITOR]) for item in captures]
    observations = [
        CitationObservation(
            observation_id=f"obs-{index}",
            sample_key=capture.sample_key,
            prompt_key=capture.prompt_key,
            platform=capture.platform,
            repetition=capture.repetition,
            citation_order=1,
            url=capture.citations[0].url,
            title=capture.citations[0].title,
            publisher="示例汽车媒体",
            visible_snippet=capture.citations[0].visible_snippet,
        )
        for index, capture in enumerate(captures, start=1)
    ]
    documents = [
        SourceDocument(
            page_id=f"page-{page}",
            url=f"https://media.example.com/guide/{page}",
            canonical_url=f"https://media.example.com/guide/{page}",
            domain="media.example.com",
            publisher="示例汽车媒体",
            title="豪华新能源 SUV 购买指南",
            source_type="review",
            access_status="reachable",
            evidence_scope="full_text",
            content_text="购买新能源汽车前应综合考虑保险、空间和充电条件。",
            fetch_method="manual_import",
        )
        for page in (0, 1)
    ]
    claims = [
        claim
        for capture in captures
        for claim in extract_answer_claims(
            capture,
            brand_name=BRAND.name,
            brand_aliases=BRAND.aliases,
            competitors=[COMPETITOR.name],
        )
    ]
    page_by_sample = {
        capture.sample_key: f"page-{capture.repetition % 2}" for capture in captures
    }
    doc_by_id = {document.page_id: document for document in documents}
    assessments = [
        assess_claim_against_source(claim, doc_by_id[page_by_sample[claim.sample_key]])
        for claim in claims
        if claim.brand_related
    ]
    return captures, analyses, observations, documents, claims, assessments


def test_source_influence_counts_coverage_and_brand_competitor_association() -> None:
    captures, analyses, observations, documents, claims, assessments = _corpus()

    influences = aggregate_source_influence(
        observations=observations,
        documents=documents,
        claims=claims,
        assessments=assessments,
    )

    domain = next(
        item
        for item in influences
        if item.scope == "domain" and item.source_key == "media.example.com"
    )
    assert domain.citation_occurrence_count == 4
    assert domain.unique_sample_count == 4
    assert domain.unique_prompt_count == 1
    assert domain.unique_platform_count == 1
    assert domain.brand_association_count == 2
    assert domain.weak_claim_count == 2
    assert "guide" in domain.content_archetypes


def test_six_layer_diagnosis_explains_visibility_evidence_source_and_stability_gaps() -> None:
    captures, analyses, observations, documents, claims, assessments = _corpus()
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

    by_code = {issue.issue_code: issue for issue in issues}
    assert {
        "brand_absent_competitor_present",
        "brand_present_not_top3",
        "citation_support_weak",
        "competitor_source_dominance",
        "source_concentration",
        "official_source_absence",
        "answer_instability",
    } <= set(by_code)
    assert set(by_code["brand_absent_competitor_present"].sample_keys) == {
        "q01-r02",
        "q01-r04",
    }
    assert by_code["citation_support_weak"].claim_ids
    assert by_code["citation_support_weak"].source_ids
    assert by_code["source_concentration"].evidence_kind == "observed"
    assert by_code["official_source_absence"].evidence_kind == "inferred"
    assert by_code["answer_instability"].prompt_keys == ["q01"]
