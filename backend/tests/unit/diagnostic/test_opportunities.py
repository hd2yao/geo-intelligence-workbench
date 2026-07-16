from __future__ import annotations

from app.core.diagnostic_contracts import (
    AnswerClaim,
    DiagnosticIssue,
    SourceDocument,
)
from app.core.opportunities import plan_content_opportunities


def _issue(
    code: str,
    *,
    layer: str,
    severity: str = "high",
    claim_ids: list[str] | None = None,
    source_ids: list[str] | None = None,
) -> DiagnosticIssue:
    return DiagnosticIssue(
        issue_id=f"issue-{code}",
        layer=layer,
        issue_code=code,
        severity=severity,
        evidence_kind="observed" if code != "competitor_source_dominance" else "inferred",
        title=code,
        detail=f"{code} 的证据说明",
        prompt_keys=["q01"],
        sample_keys=["q01-r01"],
        claim_ids=claim_ids or [],
        source_ids=source_ids or [],
        competitor_names=["问界"],
        confidence=0.8,
    )


def _claim() -> AnswerClaim:
    return AnswerClaim(
        claim_id="claim-price",
        sample_key="q01-r01",
        prompt_key="q01",
        text="蔚来 ES6 售价 33.8 万元",
        subjects=["蔚来"],
        claim_type="price",
        brand_related=True,
        numeric_values=["33.8万元"],
    )


def _source(page_id: str, source_type: str) -> SourceDocument:
    return SourceDocument(
        page_id=page_id,
        url=f"https://example.com/{page_id}",
        canonical_url=f"https://example.com/{page_id}",
        domain="example.com",
        publisher="示例发布主体",
        source_type=source_type,
        access_status="reachable",
        evidence_scope="full_text",
        content_text="示例正文",
        fetch_method="manual_import",
    )


def test_competitor_source_dominance_becomes_third_party_comparison_opportunity() -> None:
    issues = [
        _issue(
            "competitor_source_dominance",
            layer="competition",
            source_ids=["page-review"],
        )
    ]

    opportunities = plan_content_opportunities(
        issues=issues,
        claims=[],
        documents=[_source("page-review", "review")],
        platforms=["DeepSeek", "豆包", "千问"],
        repetitions=5,
    )

    opportunity = opportunities[0]
    assert opportunity.asset_type == "external_media"
    assert opportunity.priority == "P1"
    assert "review" in opportunity.recommended_source_types
    assert "page-review" in opportunity.evidence_source_ids
    assert "独立" in "".join(opportunity.evidence_requirements)
    assert opportunity.retest_platforms == ["DeepSeek", "千问", "豆包"]


def test_fact_conflict_creates_p0_correction_with_claim_and_locked_retest() -> None:
    issues = [
        _issue(
            "fact_conflict",
            layer="factuality",
            severity="critical",
            claim_ids=["claim-price"],
            source_ids=["page-conflict"],
        )
    ]

    opportunities = plan_content_opportunities(
        issues=issues,
        claims=[_claim()],
        documents=[_source("page-conflict", "media")],
        platforms=["DeepSeek"],
        repetitions=5,
    )

    opportunity = opportunities[0]
    assert opportunity.asset_type == "correction"
    assert opportunity.priority == "P0"
    assert opportunity.target_claims == ["蔚来 ES6 售价 33.8 万元"]
    assert opportunity.evidence_claim_ids == ["claim-price"]
    assert "official" in opportunity.recommended_source_types
    assert "同一 Prompt" in opportunity.success_metric
    assert opportunity.retest_repetitions == 5


def test_weak_community_citation_is_not_promoted_to_brand_fact() -> None:
    issues = [
        _issue(
            "citation_support_weak",
            layer="evidence",
            claim_ids=["claim-price"],
            source_ids=["page-community"],
        )
    ]

    opportunities = plan_content_opportunities(
        issues=issues,
        claims=[_claim()],
        documents=[_source("page-community", "community")],
        platforms=["DeepSeek"],
        repetitions=3,
    )

    opportunity = opportunities[0]
    assert opportunity.asset_type == "owned_fact_page"
    assert opportunity.recommended_source_types[0] == "official"
    assert "社区内容不能单独升级为品牌事实" in "".join(
        opportunity.evidence_requirements
    )
    assert "保证" not in opportunity.success_metric
    assert all("保证被引用" not in text for text in opportunity.limitations)


def test_issue_without_demand_or_prompt_is_not_turned_into_content_work() -> None:
    issue = _issue("source_concentration", layer="governance_attribution")
    issue = issue.model_copy(update={"prompt_keys": []})

    opportunities = plan_content_opportunities(
        issues=[issue],
        claims=[],
        documents=[],
        platforms=["DeepSeek"],
        repetitions=3,
    )

    assert opportunities == []
