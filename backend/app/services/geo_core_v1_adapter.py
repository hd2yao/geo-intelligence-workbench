from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import timezone
import json
from statistics import mean
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    MetricResult,
    SampleAnalysis,
)
from app.core.metrics import compute_metrics
from app.models import Brand
from app.models.geo_v1 import (
    ExperimentV1,
    InsightReportV1,
    PromptItemV1,
    PromptSetV1,
    RecommendationV1,
    SampleV1,
)
from app.services.geo_core_pipeline import analyze_core_samples


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


@dataclass(frozen=True)
class PromptSpec:
    key: str
    text: str
    intent: str
    journey_stage: str
    rationale: str
    priority: int = 1


def _metric_map(metrics: list[MetricResult]) -> dict[str, MetricResult]:
    return {item.metric_key: item for item in metrics}


def _value(metrics: dict[str, MetricResult], key: str) -> float | None:
    return metrics[key].value


def _group_metrics(
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
) -> dict[str, MetricResult]:
    return _metric_map(compute_metrics(captures, analyses))


def _platform_rows(
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
) -> list[dict[str, Any]]:
    analysis_by_key = {item.sample_key: item for item in analyses}
    rows: list[dict[str, Any]] = []
    for platform in sorted({item.platform for item in captures}):
        subset = [item for item in captures if item.platform == platform]
        subset_analyses = [analysis_by_key[item.sample_key] for item in subset]
        metrics = _group_metrics(subset, subset_analyses)
        valid = sum(item.eligible for item in subset_analyses)
        rows.append(
            {
                "name": platform,
                "valid": valid,
                "failed": len(subset) - valid,
                "mention_rate": _value(metrics, "brand_mention_rate"),
                "recommendation_rate": _value(metrics, "recommendation_rate"),
                "top3_rate": _value(metrics, "top3_rate"),
                "citation_rate": _value(metrics, "citation_rate"),
                "search_observed_rate": _value(metrics, "search_observed_rate"),
                "data_source": "browser_native",
            }
        )
    return rows


def _intent_rows(
    prompt_specs: list[PromptSpec],
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
) -> list[dict[str, Any]]:
    analysis_by_key = {item.sample_key: item for item in analyses}
    intent_by_key = {item.key: item.intent for item in prompt_specs}
    rows: list[dict[str, Any]] = []
    for intent in sorted({intent_by_key[item.prompt_key] for item in captures}):
        subset = [item for item in captures if intent_by_key[item.prompt_key] == intent]
        subset_analyses = [analysis_by_key[item.sample_key] for item in subset]
        metrics = _group_metrics(subset, subset_analyses)
        rows.append(
            {
                "intent": intent,
                "samples": len(subset),
                "valid_samples": sum(item.eligible for item in subset_analyses),
                "mention_rate": _value(metrics, "brand_mention_rate"),
                "top3_rate": _value(metrics, "top3_rate"),
                "top5_rate": _value(metrics, "top5_rate"),
                "gap": "校准样本量不足，需按锁定 Prompt 重复采样后再判断稳定差距。",
            }
        )
    return rows


def _competitor_rows(
    brand: BrandInput,
    competitors: list[CompetitorCandidate],
    analyses: list[SampleAnalysis],
    metrics: dict[str, MetricResult],
) -> list[dict[str, Any]]:
    eligible = [item for item in analyses if item.eligible]
    denominator = len(eligible)

    def rate(numerator: int) -> float | None:
        return round(numerator / denominator * 100, 2) if denominator else None

    brand_ranks = [item.brand_rank for item in eligible if item.brand_rank is not None]
    rows = [
        {
            "name": brand.name,
            "mention_rate": _value(metrics, "brand_mention_rate"),
            "recommendation_rate": _value(metrics, "recommendation_rate"),
            "citation_rate": _value(metrics, "citation_rate"),
            "top3_rate": _value(metrics, "top3_rate"),
            "top5_rate": _value(metrics, "top5_rate"),
            "average_rank": round(mean(brand_ranks), 2) if brand_ranks else None,
            "delta": 0,
            "is_brand": True,
        }
    ]
    for competitor in competitors:
        ranks = [
            item.competitor_ranks[competitor.name]
            for item in eligible
            if competitor.name in item.competitor_ranks
        ]
        mentions = sum(item.competitor_mentions.get(competitor.name, 0) > 0 for item in eligible)
        rows.append(
            {
                "name": competitor.name,
                "mention_rate": rate(mentions),
                "recommendation_rate": rate(sum(rank <= 5 for rank in ranks)),
                "citation_rate": None,
                "top3_rate": rate(sum(rank <= 3 for rank in ranks)),
                "top5_rate": rate(sum(rank <= 5 for rank in ranks)),
                "average_rank": round(mean(ranks), 2) if ranks else None,
                "delta": None,
                "is_brand": False,
            }
        )
    return rows


def _source_rows(captures: list[CaptureEnvelope]) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    for capture in captures:
        for citation in capture.citations:
            domain = urlsplit(citation.url).hostname or ""
            if domain:
                counts[domain.casefold().removeprefix("www.")] += 1
    return [
        {"domain": domain, "citations": count, "brand_owned": False}
        for domain, count in counts.most_common()
    ]


def build_v1_projection(
    *,
    brand: BrandInput,
    prompt_specs: list[PromptSpec],
    captures: list[CaptureEnvelope],
    competitors: list[CompetitorCandidate],
    demand_validated: bool,
    retest_repetitions: int,
) -> dict[str, Any]:
    if not captures:
        raise ValueError("至少需要一个校准样本")
    prompt_by_key = {item.key: item for item in prompt_specs}
    missing = sorted({item.prompt_key for item in captures} - set(prompt_by_key))
    if missing:
        raise ValueError(f"样本缺少 Prompt 定义：{', '.join(missing)}")
    if {item.data_source.value for item in captures} != {"browser_native"}:
        raise ValueError("原生校准报告只能包含 browser_native 样本")

    result = analyze_core_samples(
        brand=brand,
        competitors=competitors,
        captures=captures,
        demand_validated=demand_validated,
        retest_repetitions=retest_repetitions,
    )
    analyses: list[SampleAnalysis] = result["analyses"]  # type: ignore[assignment]
    metric_items: list[MetricResult] = result["metrics"]  # type: ignore[assignment]
    metrics = _metric_map(metric_items)
    valid = sum(item.eligible for item in analyses)
    captured_at = max(item.captured_at for item in captures)
    refs = {item.sample_key: f"E-{index:02d}" for index, item in enumerate(captures, 1)}

    limitations = list(result["report"].limitations)  # type: ignore[union-attr]
    limitations.append("本报告是连接器校准，不是完整基线；每个平台尚未达到重复采样要求。")
    if any(item.status == "challenge_required" for item in captures):
        limitations.append("人机验证样本只计为采集失败，不计为品牌未命中。")

    findings = [
        {
            "type": item.finding_type,
            "severity": item.severity,
            "title": item.title,
            "detail": item.detail,
            "evidence": " · ".join(refs[key] for key in item.evidence_sample_keys),
            "evidence_sample_keys": item.evidence_sample_keys,
            "platforms": item.platforms,
            "confidence": item.confidence,
        }
        for item in result["findings"]
    ]
    samples = []
    analysis_by_key = {item.sample_key: item for item in analyses}
    for capture in captures:
        analysis = analysis_by_key[capture.sample_key]
        samples.append(
            {
                "sample_key": capture.sample_key,
                "prompt_key": capture.prompt_key,
                "prompt": capture.prompt,
                "intent": prompt_by_key[capture.prompt_key].intent,
                "platform": capture.platform,
                "data_source": capture.data_source.value,
                "repetition": capture.repetition,
                "status": capture.status,
                "raw_answer": capture.raw_answer,
                "brand_mentioned": analysis.brand_mentioned,
                "recommended": analysis.recommended,
                "has_citation": analysis.citation_count > 0,
                "competitor_mentions": sorted(analysis.competitor_mentions),
                "citations": [
                    {
                        "title": citation.title or (urlsplit(citation.url).hostname or "来源"),
                        "url": citation.url,
                        "domain": (urlsplit(citation.url).hostname or "").removeprefix("www."),
                    }
                    for citation in capture.citations
                ],
                "captured_at": capture.captured_at,
                "capture_uri": capture.capture_uri,
                "answer_uri": capture.answer_uri,
                "search_requested": capture.search_requested,
                "search_observed": capture.search_observed,
            }
        )

    return {
        "summary": result["report"].executive_summary,  # type: ignore[union-attr]
        "measurement_contract": {
            "data_source": "browser_native",
            "metric_profile": "native_calibration",
            "prompt_count": len({item.prompt_key for item in captures}),
            "platform_count": len({item.platform for item in captures}),
            "repetitions": max(item.repetition for item in captures),
            "planned_samples": len(captures),
            "valid_samples": valid,
            "failed_samples": len(captures) - valid,
            "valid_rate": round(valid / len(captures) * 100, 2),
            "region": brand.market,
            "captured_at": captured_at.astimezone(timezone.utc).isoformat(),
            "transport": "playwright-persistent-browser",
            "answer_storage": "immutable-evidence-store",
            "limitations": limitations,
        },
        "funnel": {
            "answer_coverage": _value(metrics, "answer_coverage"),
            "source_visibility": _value(metrics, "search_observed_rate"),
            "brand_mention": _value(metrics, "brand_mention_rate"),
            "recommendation": _value(metrics, "recommendation_rate"),
            "brand_citation": _value(metrics, "citation_rate"),
        },
        "platform_metrics": _platform_rows(captures, analyses),
        "intent_metrics": _intent_rows(prompt_specs, captures, analyses),
        "competitor_metrics": _competitor_rows(brand, competitors, analyses, metrics),
        "source_domains": _source_rows(captures),
        "findings": findings,
        "recommendations": [item.model_dump(mode="json") for item in result["recommendations"]],
        "samples": samples,
        "metrics": [item.model_dump(mode="json") for item in metric_items],
    }


def _priority(score: float) -> str:
    if score >= 4:
        return "P0"
    if score >= 2:
        return "P1"
    return "P2"


def _phase(action_type: str) -> str:
    return {
        "measurement_quality": "30",
        "entity_fact": "30",
        "owned_site": "30",
        "content_evidence": "60",
        "external_authority": "90",
    }.get(action_type, "60")


def _add_projection_recommendations(
    db: AsyncSession,
    *,
    brand: Brand,
    report: InsightReportV1,
    projection: dict[str, Any],
    existing_titles: set[str] | None = None,
) -> None:
    samples = projection["samples"]
    evidence_refs = {
        item["sample_key"]: f"E-{index:02d}" for index, item in enumerate(samples, 1)
    }
    known_titles = existing_titles or set()
    for item in projection["recommendations"]:
        if item["title"] in known_titles:
            continue
        factors = item["priority_factors"]
        db.add(
            RecommendationV1(
                brand_id=brand.id,
                report_id=report.id,
                phase=_phase(item["action_type"]),
                priority=_priority(factors["score"]),
                title=item["title"],
                description=item["description"],
                impact=factors["impact"],
                confidence=max(1, round(factors["confidence"] * 5)),
                controllability=max(1, round(factors["controllability"] * 5)),
                effort=factors["effort"],
                target_prompts=_json(item["target_prompt_keys"]),
                evidence_refs=_json(
                    [
                        evidence_refs[key]
                        for key in item["evidence_sample_keys"]
                        if key in evidence_refs
                    ]
                ),
                success_metric=item["success_metric"],
                status="todo",
            )
        )


async def _refresh_existing_projection(
    db: AsyncSession,
    *,
    brand: Brand,
    experiment: ExperimentV1,
    projection: dict[str, Any],
) -> None:
    measurement = projection["measurement_contract"]
    samples = projection["samples"]
    captured_times = [item["captured_at"] for item in samples]
    experiment.status = (
        "completed_with_blockers" if measurement["failed_samples"] else "completed"
    )
    experiment.platforms = _json([item["name"] for item in projection["platform_metrics"]])
    experiment.planned_samples = measurement["planned_samples"]
    experiment.valid_samples = measurement["valid_samples"]
    experiment.failed_samples = measurement["failed_samples"]
    experiment.repetitions = measurement["repetitions"]
    experiment.started_at = min(captured_times).replace(tzinfo=None)
    experiment.completed_at = max(captured_times).replace(tzinfo=None)

    report = (
        await db.execute(
            select(InsightReportV1).where(InsightReportV1.experiment_id == experiment.id)
        )
    ).scalars().first()
    if report is None:
        raise RuntimeError(f"实验 {experiment.id} 缺少分析报告，无法幂等刷新")
    report.summary = projection["summary"]
    report.measurement_contract = _json(measurement)
    report.funnel = _json(projection["funnel"])
    report.platform_metrics = _json(projection["platform_metrics"])
    report.intent_metrics = _json(projection["intent_metrics"])
    report.competitor_metrics = _json(projection["competitor_metrics"])
    report.source_domains = _json(projection["source_domains"])
    report.findings = _json(projection["findings"])
    report.created_at = max(captured_times).replace(tzinfo=None)

    existing_titles = set(
        (
            await db.execute(
                select(RecommendationV1.title).where(
                    RecommendationV1.report_id == report.id
                )
            )
        ).scalars().all()
    )
    _add_projection_recommendations(
        db,
        brand=brand,
        report=report,
        projection=projection,
        existing_titles=existing_titles,
    )
    await db.commit()


async def persist_v1_projection(
    db: AsyncSession,
    *,
    brand: Brand,
    experiment_name: str,
    prompt_set_name: str,
    prompt_set_version: str,
    prompt_specs: list[PromptSpec],
    projection: dict[str, Any],
) -> tuple[ExperimentV1, bool]:
    existing = (
        await db.execute(
            select(ExperimentV1).where(
                ExperimentV1.brand_id == brand.id,
                ExperimentV1.name == experiment_name,
                ExperimentV1.data_source == "browser_native",
            )
        )
    ).scalars().first()
    if existing:
        await _refresh_existing_projection(
            db,
            brand=brand,
            experiment=existing,
            projection=projection,
        )
        return existing, False

    measurement = projection["measurement_contract"]
    samples = projection["samples"]
    prompt_set = PromptSetV1(
        brand_id=brand.id,
        name=prompt_set_name,
        version=prompt_set_version,
        status="calibration",
        source="browser_native",
        research_goal="验证国内消费端 AI 网页采集、分析与证据链；不作为完整基线。",
    )
    db.add(prompt_set)
    await db.flush()

    prompt_items: dict[str, PromptItemV1] = {}
    for spec in prompt_specs:
        item = PromptItemV1(
            prompt_set_id=prompt_set.id,
            text=spec.text,
            intent=spec.intent,
            journey_stage=spec.journey_stage,
            priority=spec.priority,
            rationale=spec.rationale,
            is_active=True,
        )
        db.add(item)
        prompt_items[spec.key] = item
    await db.flush()

    captured_times = [item["captured_at"] for item in samples]
    experiment = ExperimentV1(
        brand_id=brand.id,
        prompt_set_id=prompt_set.id,
        name=experiment_name,
        status="completed_with_blockers" if measurement["failed_samples"] else "completed",
        data_source="browser_native",
        platforms=_json([item["name"] for item in projection["platform_metrics"]]),
        planned_samples=measurement["planned_samples"],
        valid_samples=measurement["valid_samples"],
        failed_samples=measurement["failed_samples"],
        repetitions=measurement["repetitions"],
        started_at=min(captured_times).replace(tzinfo=None),
        completed_at=max(captured_times).replace(tzinfo=None),
    )
    db.add(experiment)
    await db.flush()

    for item in samples:
        db.add(
            SampleV1(
                experiment_id=experiment.id,
                prompt_id=prompt_items[item["prompt_key"]].id,
                platform=item["platform"],
                data_source="browser_native",
                repetition=item["repetition"],
                status=item["status"],
                raw_answer=item["raw_answer"],
                brand_mentioned=item["brand_mentioned"] is True,
                recommended=item["recommended"] is True,
                has_citation=item["has_citation"],
                competitor_mentions=_json(item["competitor_mentions"]),
                citations=_json(item["citations"]),
                captured_at=item["captured_at"].replace(tzinfo=None),
            )
        )

    report = InsightReportV1(
        experiment_id=experiment.id,
        brand_id=brand.id,
        summary=projection["summary"],
        measurement_contract=_json(measurement),
        funnel=_json(projection["funnel"]),
        platform_metrics=_json(projection["platform_metrics"]),
        intent_metrics=_json(projection["intent_metrics"]),
        competitor_metrics=_json(projection["competitor_metrics"]),
        source_domains=_json(projection["source_domains"]),
        findings=_json(projection["findings"]),
        created_at=max(captured_times).replace(tzinfo=None),
    )
    db.add(report)
    await db.flush()

    _add_projection_recommendations(
        db,
        brand=brand,
        report=report,
        projection=projection,
    )

    await db.commit()
    await db.refresh(experiment)
    return experiment, True
