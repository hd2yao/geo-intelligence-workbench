from __future__ import annotations

import json
from pathlib import Path

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    FactCandidate,
    GeoDataSource,
    SourceRecord,
)
from app.services.geo_core_pipeline import analyze_core_samples, plan_core_analysis


FIXTURE = Path(__file__).parents[1] / "fixtures" / "geo_core" / "unseen_brand.json"


def test_unseen_brand_runs_from_research_inputs_to_evidence_backed_report() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    brand = BrandInput.model_validate(payload["brand"])
    sources = [SourceRecord.model_validate(item) for item in payload["sources"]]
    facts = [
        FactCandidate(
            subject=brand.name,
            predicate="产品",
            value=product,
            source_ids=["src-own-001"],
            status="approved",
            confidence=0.9,
        )
        for product in brand.products
    ]
    competitors = [
        CompetitorCandidate(
            name="净水品牌A",
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        )
    ]

    plan = plan_core_analysis(
        brand=brand,
        sources=sources,
        facts=facts,
        competitors=competitors,
        baseline_limit=12,
    )
    baseline = plan["baseline_prompts"]
    captures = [
        CaptureEnvelope(
            sample_key=f"blind-{index}",
            prompt_key=prompt.stable_key,
            prompt=prompt.text,
            platform="手工盲测",
            data_source=GeoDataSource.MANUAL_IMPORT,
            repetition=1,
            status="valid",
            raw_answer="1. 净水品牌A\n2. 其他品牌",
            search_requested=True,
            search_observed=True,
        )
        for index, prompt in enumerate(baseline[:3], start=1)
    ]
    captures.append(
        CaptureEnvelope(
            sample_key="blind-failed",
            prompt_key=baseline[3].stable_key,
            prompt=baseline[3].text,
            platform="手工盲测",
            data_source=GeoDataSource.MANUAL_IMPORT,
            repetition=1,
            status="parser_failure",
            search_requested=True,
        )
    )

    result = analyze_core_samples(
        brand=brand,
        competitors=competitors,
        captures=captures,
        demand_validated=True,
        retest_repetitions=3,
    )
    report = result["report"]

    assert len(plan["prompt_candidates"]) >= 24
    assert len(baseline) == 12
    assert report.brand.name == "澄明净水"
    assert report.measurement_contract.planned_samples == 4
    assert report.measurement_contract.failed_samples == 1
    assert any(item.finding_type == "data_quality_issue" for item in report.findings)
    assert any(item.finding_type == "visibility_gap" for item in report.findings)
    for recommendation in report.recommendations:
        assert set(recommendation.evidence_sample_keys) <= set(report.evidence_index)
