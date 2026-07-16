from __future__ import annotations

from hashlib import sha256
import json

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CoreReport,
    EvidenceIndexEntry,
    Finding,
    MeasurementContract,
    MetricResult,
    Recommendation,
    SampleAnalysis,
)


def _report_id(
    brand: BrandInput,
    captures: list[CaptureEnvelope],
    metrics: list[MetricResult],
) -> str:
    payload = {
        "brand": brand.model_dump(mode="json"),
        "samples": sorted(item.sample_key for item in captures),
        "metrics": [item.model_dump(mode="json") for item in metrics],
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return f"report-{sha256(encoded).hexdigest()[:20]}"


def _summary(findings: list[Finding], valid: int, planned: int) -> str:
    if not findings:
        return f"本次 {planned} 个计划样本中有 {valid} 个有效样本，尚未触发规则型差距；仍需结合事实和人工复核。"
    top = findings[0]
    titles = "；".join(item.title for item in findings[:2])
    return f"本次 {planned} 个计划样本中有 {valid} 个有效样本。重点发现：{titles}。{top.detail}"


def build_report(
    brand: BrandInput,
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
    metrics: list[MetricResult],
    findings: list[Finding],
    recommendations: list[Recommendation],
) -> CoreReport:
    valid = sum(item.eligible for item in analyses)
    prompt_keys = {item.prompt_key for item in captures}
    platforms = sorted({item.platform for item in captures})
    data_sources = sorted({item.data_source for item in captures}, key=lambda item: item.value)
    repetitions = max((item.repetition for item in captures), default=1)
    evidence_index = {
        item.sample_key: EvidenceIndexEntry(
            prompt_key=item.prompt_key,
            platform=item.platform,
            repetition=item.repetition,
            status=item.status,
            data_source=item.data_source,
        )
        for item in captures
    }
    limitations = ["网页原生、API、搜索 API 和导入数据不得混合口径。"]
    if any("small_sample" in metric.quality_flags for metric in metrics):
        limitations.append("部分指标样本量较小，只展示描述性结果，不声明统计显著或因果。")
    return CoreReport(
        report_id=_report_id(brand, captures, metrics),
        brand=brand,
        executive_summary=_summary(findings, valid, len(captures)),
        measurement_contract=MeasurementContract(
            data_sources=data_sources,
            platforms=platforms,
            prompt_count=len(prompt_keys),
            repetitions=repetitions,
            planned_samples=len(captures),
            valid_samples=valid,
            failed_samples=len(captures) - valid,
        ),
        metrics=metrics,
        findings=findings,
        recommendations=recommendations,
        evidence_index=evidence_index,
        limitations=limitations,
    )
