from __future__ import annotations

from app.core.claim_evidence import (
    assess_claim_against_source,
    extract_answer_claims,
    review_assessment,
)
from app.core.contracts import CaptureEnvelope, GeoDataSource
from app.core.diagnostic_contracts import SourceDocument


def _capture() -> CaptureEnvelope:
    return CaptureEnvelope(
        sample_key="q01-r01",
        prompt_key="q01",
        prompt="豪华新能源 SUV 怎么选？",
        platform="DeepSeek",
        data_source=GeoDataSource.REFERENCE_IMPORT,
        repetition=1,
        status="valid",
        raw_answer=(
            "蔚来 ES6 售价 33.8 万元，并支持换电服务。"
            "问界 M7 售价 24.98 万元，在价格方面更低。"
            "综合来看，预算充足且看重换电可考虑蔚来。"
        ),
        search_requested=True,
        search_observed=True,
        citations=[],
    )


def _source(
    page_id: str,
    text: str,
    *,
    status: str = "reachable",
    scope: str = "full_text",
) -> SourceDocument:
    return SourceDocument(
        page_id=page_id,
        url=f"https://example.com/{page_id}",
        canonical_url=f"https://example.com/{page_id}",
        domain="example.com",
        publisher="示例发布主体",
        title="车型资料",
        access_status=status,
        evidence_scope=scope,
        content_text=text,
        fetch_method="manual_import" if text else "not_fetched",
    )


def test_extract_claims_identifies_brand_competitor_numbers_and_types() -> None:
    claims = extract_answer_claims(
        _capture(),
        brand_name="蔚来",
        brand_aliases=["NIO"],
        competitors=["问界"],
    )

    assert len(claims) == 3
    assert claims[0].brand_related is True
    assert claims[0].subjects == ["蔚来"]
    assert claims[0].numeric_values == ["33.8万元"]
    assert claims[0].claim_type == "price"
    assert claims[1].competitor_names == ["问界"]
    assert claims[1].numeric_values == ["24.98万元"]
    assert claims[2].claim_type == "recommendation"
    assert all(claim.requires_citation for claim in claims)


def test_extract_claims_preserves_explicit_deepseek_reference_orders() -> None:
    capture = _capture().model_copy(
        update={
            "raw_answer": (
                "蔚来支持换电服务-\n3\n-\n6\n。"
                "问界适合家庭用户-\n2\n。"
            )
        }
    )

    claims = extract_answer_claims(
        capture,
        brand_name="蔚来",
        brand_aliases=[],
        competitors=["问界"],
    )

    assert len(claims) == 2
    assert claims[0].citation_orders == [3, 6]
    assert claims[0].text == "蔚来支持换电服务"
    assert claims[1].citation_orders == [2]


def test_claim_support_precheck_distinguishes_supported_partial_irrelevant_and_unverified() -> None:
    claim = extract_answer_claims(
        _capture(), brand_name="蔚来", brand_aliases=[], competitors=["问界"]
    )[0]
    sources = [
        _source(
            "supported",
            "蔚来官方车型资料显示，ES6 起售价为 33.8 万元，并支持换电服务。",
        ),
        _source("partial", "蔚来 ES6 支持换电服务，具体售价请以配置页为准。"),
        _source("irrelevant", "购买新能源汽车前应综合考虑保险、空间和充电条件。"),
        _source("unverified", "", status="restricted", scope="none"),
    ]

    assessments = [assess_claim_against_source(claim, source) for source in sources]

    assert [item.support_level for item in assessments] == [
        "supported",
        "partial",
        "unsupported",
        "unverified",
    ]
    assert all(item.assessment_mode == "deterministic" for item in assessments)
    assert all(item.review_status == "pending_review" for item in assessments)
    assert all(item.reasons for item in assessments)


def test_conflicting_price_is_flagged_conservatively_and_manual_review_is_explicit() -> None:
    claim = extract_answer_claims(
        _capture(), brand_name="蔚来", brand_aliases=[], competitors=["问界"]
    )[0]
    source = _source(
        "conflict",
        "蔚来 ES6 的起售价为 35.8 万元，价格以官方配置页为准。",
    )

    automated = assess_claim_against_source(claim, source)
    reviewed = review_assessment(
        automated,
        support_level="contradicted",
        reason="人工核对确认同一车型、同一价格口径存在冲突。",
    )

    assert automated.support_level == "contradicted"
    assert automated.review_status == "pending_review"
    assert reviewed.assessment_mode == "manual"
    assert reviewed.review_status == "reviewed"
    assert reviewed.confidence == 1
