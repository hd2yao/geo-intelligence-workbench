from __future__ import annotations

import json
from pathlib import Path

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
)
from app.core.diagnostic_contracts import SourceDocument
from app.services.geo_diagnostic_pipeline import run_diagnostic_pipeline
from app.services.geo_nio_research_case import SNAPSHOT
from app.services.research_diagnostic_bridge import (
    assess_research_diagnostic_coverage,
    render_research_foundation_markdown,
)


FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures" / "geo_diagnostic"


def _run_fixture(name: str) -> tuple[dict, dict[str, object]]:
    payload = json.loads((FIXTURE_ROOT / name).read_text(encoding="utf-8"))
    result = run_diagnostic_pipeline(
        brand=BrandInput.model_validate(payload["brand"]),
        competitors=[
            CompetitorCandidate.model_validate(item) for item in payload["competitors"]
        ],
        captures=[CaptureEnvelope.model_validate(item) for item in payload["captures"]],
        source_documents=[
            SourceDocument.model_validate(item) for item in payload["source_documents"]
        ],
        retest_repetitions=5,
    )
    return payload, result


def test_nio_public_case_reproduces_reference_counts_and_surfaces_claim_mismatch() -> None:
    payload, result = _run_fixture("nio_public_case.json")

    assert payload["provenance"]["license"] == "MIT"
    assert len(result["analyses"]) == 20
    summary = result["source_summary"]
    assert summary.citation_occurrence_count == 199
    assert summary.unique_raw_url_count == 78
    assert summary.unique_url_count == 76
    assert summary.unique_domain_count == 32
    mention_order_ranks = [
        item.brand_mention_order_rank
        for item in result["analyses"]
        if item.brand_mention_order_rank is not None
    ]
    assert len(mention_order_ranks) == 19
    assert sum(rank <= 3 for rank in mention_order_ranks) == 8
    assert sum(rank <= 5 for rank in mention_order_ranks) == 17
    assert round(sum(mention_order_ranks) / len(mention_order_ranks), 6) == 3.631579
    report = result["report"]
    assert report.brand_first_mention_top3_rate == 40.0
    assert report.brand_first_mention_top5_rate == 85.0
    assert report.full_text_source_count == 0
    assert report.snippet_only_source_count == 76
    assert len(report.prompt_summaries) == 4
    assert len(report.competitor_summaries) == 17
    assert report.source_type_summaries
    issue_codes = {item.issue_code for item in result["issues"]}
    assert "source_body_coverage_low" in issue_codes
    assert "claim_linkage_coverage_low" in issue_codes
    for opportunity in result["opportunities"]:
        if opportunity.priority in {"P0", "P1"}:
            assert opportunity.evidence_sample_keys
            assert opportunity.evidence_claim_ids
            assert opportunity.evidence_source_ids

    target_claim = next(
        claim for claim in result["claims"] if "未来天价换电成本" in claim.text
    )
    people_pages = {
        document.page_id
        for document in result["source_documents"]
        if document.domain == "finance.people.com.cn"
    }
    assessments = [
        item
        for item in result["assessments"]
        if item.claim_id == target_claim.claim_id and item.page_id in people_pages
    ]
    assert assessments
    assert {item.support_level for item in assessments} == {"unsupported"}
    assert all(item.review_status == "pending_review" for item in assessments)
    assert all(item.linkage_method == "explicit_marker" for item in assessments)
    assert result["report"].review_queue_count < 1000
    assert "未来天价换电成本" in result["markdown"]
    assert "finance.people.com.cn" in result["markdown"]
    assert "unsupported" in result["markdown"]


def test_unseen_brand_uses_the_same_diagnostic_chain_without_brand_specific_logic() -> None:
    payload, result = _run_fixture("unseen_brand_case.json")

    assert result["report"].brand_name == payload["brand"]["name"]
    assert result["claims"]
    assert result["assessments"]
    assert any(item.brand_related for item in result["claims"])
    assert all("蔚来" not in item.text for item in result["claims"])


def test_nio_front_research_is_bridged_to_prompt_coverage_before_ai_diagnosis() -> None:
    payload = json.loads(
        (FIXTURE_ROOT / "nio_public_case.json").read_text(encoding="utf-8")
    )
    captures = [CaptureEnvelope.model_validate(item) for item in payload["captures"]]

    coverage = assess_research_diagnostic_coverage(SNAPSHOT, captures)
    markdown = render_research_foundation_markdown(SNAPSHOT, coverage)

    assert coverage.research_inventory_ready is True
    assert coverage.source_count == 19
    assert coverage.reachable_source_count == 18
    assert coverage.source_tier_counts == {
        "authoritative": 2,
        "community": 6,
        "media": 4,
        "official": 7,
    }
    assert coverage.fact_count == 20
    assert coverage.demand_signal_count == 10
    assert coverage.competitor_count == 8
    assert coverage.confirmed_competitor_count == 5
    assert coverage.explicitly_covered_signal_count == 1
    assert coverage.explicit_signal_coverage_rate == 10.0
    assert "需求信号与 Prompt 显式覆盖" in markdown
    assert "BaaS" in markdown
    assert "未显式覆盖" in markdown
