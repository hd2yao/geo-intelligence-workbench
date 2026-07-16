from app.core.analyze import analyze_capture
from app.core.contracts import BrandInput, CaptureEnvelope, Finding, GeoDataSource
from app.core.findings import generate_findings
from app.core.metrics import compute_metrics
from app.core.recommend import plan_recommendations
from app.core.report import _summary, build_report


BRAND = BrandInput(
    name="蔚来",
    aliases=["NIO"],
    website="https://www.nio.cn/",
    market="中国大陆",
    language="zh-CN",
)


def test_report_summary_includes_two_leading_findings() -> None:
    findings = [
        Finding(
            finding_id=f"finding-{index}",
            finding_type="data_quality_issue" if index == 1 else "visibility_gap",
            severity="high",
            title=title,
            detail="结论详情",
            evidence_sample_keys=[f"sample-{index}"],
            observed_pattern="已观察模式",
            confidence=1,
        )
        for index, title in enumerate(("采样质量不足", "特定问题存在品牌可见性缺口"), 1)
    ]
    summary = _summary(findings, valid=7, planned=9)

    assert "采样质量不足" in summary
    assert "特定问题存在品牌可见性缺口" in summary


def _nio_captures() -> list[CaptureEnvelope]:
    ranks = [2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 5, 5, 6, 7, None]
    captures = []
    for index, brand_rank in enumerate(ranks, start=1):
        lines = []
        for rank in range(1, 8):
            name = "蔚来" if rank == brand_rank else f"竞品{rank}"
            lines.append(f"{rank}. {name}：候选品牌。")
        captures.append(
            CaptureEnvelope(
                sample_key=f"nio-{index:02d}",
                prompt_key=f"nio-prompt-{((index - 1) // 5) + 1}",
                prompt="新能源汽车品牌推荐",
                platform="DeepSeek",
                data_source=GeoDataSource.REFERENCE_IMPORT,
                repetition=((index - 1) % 5) + 1,
                status="valid",
                raw_answer="\n".join(lines),
                search_requested=True,
                search_observed=True,
                citations=[],
            )
        )
    return captures


def test_nio_samples_recompute_known_visibility_metrics_and_findings() -> None:
    captures = _nio_captures()
    analyses = [analyze_capture(item, BRAND, []) for item in captures]
    metrics = compute_metrics(captures, analyses)
    metric_map = {item.metric_key: item for item in metrics}
    findings = generate_findings(captures, analyses, metrics)

    assert metric_map["brand_mention_rate"].value == 95.0
    assert metric_map["top5_rate"].value == 85.0
    assert metric_map["top3_rate"].value == 40.0
    assert any(item.finding_type == "decision_evidence_gap" for item in findings)


def test_report_is_stable_and_every_action_has_evidence_index_entries() -> None:
    captures = _nio_captures()
    analyses = [analyze_capture(item, BRAND, []) for item in captures]
    metrics = compute_metrics(captures, analyses)
    findings = generate_findings(captures, analyses, metrics)
    recommendations = plan_recommendations(findings, captures)

    first = build_report(BRAND, captures, analyses, metrics, findings, recommendations)
    second = build_report(BRAND, captures, analyses, metrics, findings, recommendations)

    assert first.model_dump() == second.model_dump()
    assert first.report_id.startswith("report-")
    assert first.measurement_contract.planned_samples == 20
    assert first.executive_summary
    assert set(first.evidence_index) == {item.sample_key for item in captures}
    for recommendation in first.recommendations:
        assert set(recommendation.evidence_sample_keys) <= set(first.evidence_index)
