from __future__ import annotations

from datetime import datetime

from app.core.contracts import BrandInput, CaptureEnvelope
from app.services.geo_brand_research import (
    CompetitorEvidenceSpec,
    DemandSignalSpec,
    ResearchFactSpec,
    ResearchSnapshotSpec,
    ResearchSourceSpec,
)
from app.services.research_diagnostic_bridge import (
    assess_research_diagnostic_coverage,
    render_research_foundation_markdown,
)


def _snapshot() -> ResearchSnapshotSpec:
    captured_at = datetime(2026, 7, 16, 12, 0, 0)
    return ResearchSnapshotSpec(
        name="测试品牌公开研究基线",
        version="test-v1",
        brand_input=BrandInput(
            name="测试品牌",
            aliases=[],
            website="https://brand.example",
            market="中国大陆",
            language="zh-CN",
        ),
        sources=(
            ResearchSourceSpec(
                "official",
                "brand_website",
                "official",
                "https://brand.example",
                "品牌官网",
                "测试品牌",
                "reachable",
                "官网事实摘要",
                captured_at,
            ),
            ResearchSourceSpec(
                "community",
                "community_thread",
                "community",
                "https://community.example/thread",
                "用户讨论",
                "社区",
                "restricted",
                "登录受限，不计为已读取正文。",
                captured_at,
            ),
        ),
        facts=(
            ResearchFactSpec(
                "fact-1",
                "service",
                "测试品牌",
                "服务能力",
                "提供售后服务",
                ("official",),
                "来自官网。",
            ),
        ),
        demand_signals=(
            DemandSignalSpec(
                "quality",
                "community",
                "质量与可靠性",
                "这个品牌长期使用靠谱吗？",
                "用户关心可靠性。",
                "community",
                5,
            ),
            DemandSignalSpec(
                "cost",
                "community",
                "长期成本",
                "长期使用成本和费用是多少？",
                "用户关心成本。",
                "community",
                4,
            ),
        ),
        competitors=(
            CompetitorEvidenceSpec(
                "竞品甲",
                "discovered",
                "direct",
                "confirmed",
                ("community",),
                "同一购买决策出现。",
            ),
        ),
        gaps=(
            {"type": "restricted_channel", "title": "社区登录墙", "detail": "无法读取正文。"},
        ),
    )


def _capture() -> CaptureEnvelope:
    return CaptureEnvelope(
        sample_key="q01-r01",
        prompt_key="q01",
        prompt="哪个品牌更靠谱？",
        platform="DeepSeek",
        data_source="reference_import",
        repetition=1,
        status="valid",
        raw_answer="测试品牌与竞品甲各有特点。",
    )


def test_bridge_keeps_research_inventory_and_conservative_prompt_coverage() -> None:
    snapshot = _snapshot()

    coverage = assess_research_diagnostic_coverage(snapshot, [_capture()])

    assert coverage.source_count == 2
    assert coverage.reachable_source_count == 1
    assert coverage.restricted_source_count == 1
    assert coverage.source_tier_counts == {"community": 1, "official": 1}
    assert coverage.fact_count == 1
    assert coverage.demand_signal_count == 2
    assert coverage.explicitly_covered_signal_count == 1
    assert coverage.explicit_signal_coverage_rate == 50.0
    assert coverage.confirmed_competitor_count == 1
    assert coverage.research_gap_count == 1
    by_key = {item.signal_key: item for item in coverage.demand_prompt_coverage}
    assert by_key["quality"].coverage_status == "explicitly_covered"
    assert by_key["quality"].matched_prompt_keys == ["q01"]
    assert by_key["cost"].coverage_status == "not_explicitly_covered"


def test_research_foundation_report_exposes_every_front_stage_ledger() -> None:
    snapshot = _snapshot()
    coverage = assess_research_diagnostic_coverage(snapshot, [_capture()])

    markdown = render_research_foundation_markdown(snapshot, coverage)

    assert "前置公开研究与研究门" in markdown
    assert "来源台账" in markdown
    assert "事实台账" in markdown
    assert "需求信号与 Prompt 显式覆盖" in markdown
    assert "竞品证据台账" in markdown
    assert "前置研究缺口" in markdown
    assert "品牌官网" in markdown
    assert "提供售后服务" in markdown
    assert "长期使用成本和费用是多少" in markdown
    assert "未显式覆盖" in markdown
