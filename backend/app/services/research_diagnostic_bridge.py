from __future__ import annotations

from collections import Counter

from app.core.contracts import CaptureEnvelope
from app.core.diagnostic_contracts import (
    DemandPromptCoverage,
    ResearchDiagnosticCoverage,
)
from app.services.geo_brand_research import ResearchSnapshotSpec


_TOPIC_GROUPS = {
    "quality_reliability": ("质量", "可靠", "靠谱", "故障", "投诉", "耐用"),
    "after_sales": ("售后", "服务中心", "维修", "维保", "异地维修"),
    "charging": ("家充", "充电", "补能", "换电", "超充", "充电桩"),
    "cost": ("成本", "费用", "价格", "权益", "租电", "买断", "baas"),
    "battery": ("电池", "衰减"),
    "availability": ("排队", "站点", "可用性"),
    "long_trip": ("长途", "高速", "跨城"),
    "experience_process": ("全过程", "流程", "多久", "步骤", "体验"),
    "housing_constraint": ("固定车位", "老旧小区", "安装", "住宅"),
}


def _topic_groups(value: str) -> set[str]:
    lowered = value.casefold()
    return {
        group
        for group, keywords in _TOPIC_GROUPS.items()
        if any(keyword in lowered for keyword in keywords)
    }


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator * 100, 2)


def assess_research_diagnostic_coverage(
    snapshot: ResearchSnapshotSpec,
    captures: list[CaptureEnvelope],
) -> ResearchDiagnosticCoverage:
    prompt_by_key = {
        capture.prompt_key: capture.prompt
        for capture in captures
    }
    prompt_groups = {
        key: _topic_groups(prompt)
        for key, prompt in prompt_by_key.items()
    }
    signal_coverage = []
    for signal in snapshot.demand_signals:
        # 先以研究阶段已经归类的主题为准，避免一句话里的次要词（例如
        # “长途补能哪个更靠谱”中的“靠谱”）把宽泛可靠性 Prompt 误判为
        # 已覆盖长途补能场景。主题无法映射时才回退到用户原话。
        signal_groups = _topic_groups(signal.theme) or _topic_groups(signal.user_language)
        matches = sorted(
            key
            for key, groups in prompt_groups.items()
            if signal_groups and signal_groups & groups
        )
        matched_groups = sorted(
            {
                group
                for key in matches
                for group in signal_groups & prompt_groups[key]
            }
        )
        signal_coverage.append(
            DemandPromptCoverage(
                signal_key=signal.signal_key,
                theme=signal.theme,
                user_language=signal.user_language,
                coverage_status=(
                    "explicitly_covered" if matches else "not_explicitly_covered"
                ),
                matched_prompt_keys=matches,
                matched_topic_groups=matched_groups,
            )
        )

    tier_counts = Counter(source.source_tier for source in snapshot.sources)
    type_counts = Counter(source.source_type for source in snapshot.sources)
    reachable = sum(source.status == "reachable" for source in snapshot.sources)
    restricted = sum(source.status == "restricted" for source in snapshot.sources)
    confirmed_competitors = sum(
        competitor.review_status == "confirmed"
        for competitor in snapshot.competitors
    )
    covered = sum(
        item.coverage_status == "explicitly_covered"
        for item in signal_coverage
    )
    required_tiers = {"official", "authoritative", "media", "community"}
    inventory_ready = all(
        (
            reachable >= 10,
            required_tiers.issubset(tier_counts),
            len(snapshot.facts) >= 15,
            len(snapshot.demand_signals) >= 6,
            confirmed_competitors >= 5,
        )
    )
    return ResearchDiagnosticCoverage(
        source_count=len(snapshot.sources),
        reachable_source_count=reachable,
        restricted_source_count=restricted,
        source_tier_counts=dict(sorted(tier_counts.items())),
        source_type_counts=dict(sorted(type_counts.items())),
        fact_count=len(snapshot.facts),
        multi_source_fact_count=sum(
            len(fact.source_ids) >= 2 for fact in snapshot.facts
        ),
        demand_signal_count=len(snapshot.demand_signals),
        explicitly_covered_signal_count=covered,
        explicit_signal_coverage_rate=_percentage(covered, len(snapshot.demand_signals)),
        competitor_count=len(snapshot.competitors),
        confirmed_competitor_count=confirmed_competitors,
        research_gap_count=len(snapshot.gaps),
        ai_prompt_count=len(prompt_by_key),
        research_inventory_ready=inventory_ready,
        demand_prompt_coverage=signal_coverage,
        limitations=[
            "显式主题覆盖只检查 Prompt 是否直接包含同类需求语义，不把宽泛推荐问题自动视为覆盖全部用户需求。",
            "来源台账中的 evidence_excerpt 是采集时可见摘要；只有保存完整正文并完成声明级复核后，才能称为完整内容审计。",
            "官方主张、第三方评价和社区需求必须分开归因，不能相互替代。",
        ],
    )


def _cell(value: object) -> str:
    return str(value).replace("|", "¦").replace("\n", " ").strip()


def render_research_foundation_markdown(
    snapshot: ResearchSnapshotSpec,
    coverage: ResearchDiagnosticCoverage,
) -> str:
    coverage_by_key = {
        item.signal_key: item for item in coverage.demand_prompt_coverage
    }
    readiness = "通过" if coverage.research_inventory_ready else "未通过"
    coverage_rate = (
        "无数据"
        if coverage.explicit_signal_coverage_rate is None
        else f"{coverage.explicit_signal_coverage_rate}%"
    )
    lines = [
        "## 前置公开研究与研究门",
        "",
        (
            f"研究库存门：**{readiness}**。共 {coverage.source_count} 个来源，"
            f"其中 {coverage.reachable_source_count} 个可访问、"
            f"{coverage.restricted_source_count} 个受限；{coverage.fact_count} 条有来源事实、"
            f"{coverage.demand_signal_count} 个需求信号、{coverage.competitor_count} 个竞品候选"
            f"（{coverage.confirmed_competitor_count} 个已确认）。"
        ),
        (
            f"当前 {coverage.ai_prompt_count} 个 AI Prompt 仅显式覆盖 "
            f"{coverage.explicitly_covered_signal_count}/{coverage.demand_signal_count} 个需求主题"
            f"（{coverage_rate}）。这不是模型能力评分，而是检查采样问题是否真正来自前置研究。"
        ),
        "",
        "### 来源台账",
        "",
        "| 层级 | 类型 | 状态 | 发布主体 | 标题 | 可见证据 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for source in snapshot.sources:
        lines.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in (
                    source.source_tier,
                    source.source_type,
                    source.status,
                    source.publisher,
                    source.title,
                    source.evidence_excerpt,
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "### 事实台账",
            "",
            "| 类别 | 主体 | 属性 | 值 | 来源 | 置信度 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for fact in snapshot.facts:
        lines.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in (
                    fact.category,
                    fact.subject,
                    fact.predicate,
                    fact.value,
                    "、".join(fact.source_ids),
                    fact.confidence,
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "### 需求信号与 Prompt 显式覆盖",
            "",
            "| 主题 | 用户原话 | 来源 | 强度 | 当前采样覆盖 |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for signal in snapshot.demand_signals:
        item = coverage_by_key[signal.signal_key]
        status = (
            f"已覆盖：{'、'.join(item.matched_prompt_keys)}"
            if item.coverage_status == "explicitly_covered"
            else "未显式覆盖"
        )
        lines.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in (
                    signal.theme,
                    signal.user_language,
                    signal.source_key,
                    signal.strength,
                    status,
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "### 竞品证据台账",
            "",
            "| 竞品 | 关系 | 状态 | 证据来源 | 理由 |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for competitor in snapshot.competitors:
        lines.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in (
                    competitor.competitor_name,
                    competitor.relationship,
                    competitor.review_status,
                    "、".join(competitor.evidence_source_ids),
                    competitor.rationale,
                )
            )
            + " |"
        )

    lines.extend(["", "### 前置研究缺口", ""])
    if not snapshot.gaps:
        lines.append("- 当前未登记前置研究缺口；不等于不存在缺口。")
    for gap in snapshot.gaps:
        lines.append(
            f"- [{_cell(gap.get('type', 'gap'))}] {_cell(gap.get('title', '未命名缺口'))}："
            f"{_cell(gap.get('detail', ''))}"
        )
    lines.extend(["", "### 前置研究边界", ""])
    lines.extend(f"- {item}" for item in coverage.limitations)
    return "\n".join(lines).rstrip() + "\n"
