from __future__ import annotations

from app.core.analyze import analyze_capture
from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    FactCandidate,
    SourceRecord,
)
from app.core.findings import generate_findings
from app.core.metrics import compute_metrics
from app.core.prompts import generate_prompt_universe, select_baseline_prompts
from app.core.recommend import plan_recommendations
from app.core.report import build_report
from app.core.research import (
    confirmed_direct_competitors,
    detect_fact_conflicts,
    rank_competitor_candidates,
    unique_sources,
)


def plan_core_analysis(
    *,
    brand: BrandInput,
    sources: list[SourceRecord],
    facts: list[FactCandidate],
    competitors: list[CompetitorCandidate],
    baseline_limit: int,
) -> dict[str, object]:
    reviewed_sources = unique_sources(sources)
    reviewed_facts, research_gaps = detect_fact_conflicts(facts)
    ranked_competitors = rank_competitor_candidates(competitors)
    confirmed_competitors = confirmed_direct_competitors(ranked_competitors)
    prompt_candidates = generate_prompt_universe(
        brand,
        reviewed_facts,
        confirmed_competitors,
        reviewed_sources,
    )
    baseline_prompts = select_baseline_prompts(
        prompt_candidates,
        limit=baseline_limit,
    )
    return {
        "brand": brand,
        "sources": reviewed_sources,
        "facts": reviewed_facts,
        "research_gaps": research_gaps,
        "competitor_candidates": ranked_competitors,
        "confirmed_competitors": confirmed_competitors,
        "prompt_candidates": prompt_candidates,
        "baseline_prompts": baseline_prompts,
    }


def analyze_core_samples(
    *,
    brand: BrandInput,
    competitors: list[CompetitorCandidate],
    captures: list[CaptureEnvelope],
    demand_validated: bool,
    retest_repetitions: int,
) -> dict[str, object]:
    analyses = [analyze_capture(item, brand, competitors) for item in captures]
    metrics = compute_metrics(captures, analyses)
    findings = generate_findings(
        captures,
        analyses,
        metrics,
        demand_validated=demand_validated,
    )
    recommendations = plan_recommendations(
        findings,
        captures,
        repetitions=retest_repetitions,
    )
    report = build_report(
        brand,
        captures,
        analyses,
        metrics,
        findings,
        recommendations,
    )
    return {
        "analyses": analyses,
        "metrics": metrics,
        "findings": findings,
        "recommendations": recommendations,
        "report": report,
    }
