from __future__ import annotations

from hashlib import sha256

from app.core.contracts import (
    CaptureEnvelope,
    Finding,
    PriorityFactors,
    Recommendation,
    RetestContract,
)


ACTION_MAP = {
    "data_quality_issue": (
        "measurement_quality",
        "恢复可审计采样",
        "修复登录、挑战、超时或解析问题后补齐失败样本；不得用 API 或品牌未命中填补。",
        5,
        1.0,
        2,
        "有效样本率达到 90% 以上，且失败原因可审计",
    ),
    "decision_evidence_gap": (
        "content_evidence",
        "补齐优先推荐所需的决策证据",
        "围绕选型标准、适用边界、对比事实、案例和限制条件建立可核验的比较证据。",
        5,
        0.9,
        3,
        "Top 3 入选率提高，且原始样本可下钻",
    ),
    "visibility_gap": (
        "content_evidence",
        "补齐目标场景的品类与品牌证据",
        "针对品牌缺席的用户问题补充定义、场景、比较和可核验事实。",
        5,
        0.8,
        3,
        "目标 Prompt 的品牌提及率提高",
    ),
    "category_whitespace": (
        "content_evidence",
        "验证并建设品类教育入口",
        "先确认真实需求，再建立问题定义、选择标准和可验证的品类教育资产。",
        4,
        0.8,
        3,
        "需求证据得到验证，并形成可重复测量的品类 Prompt",
    ),
    "citation_gap": (
        "external_authority",
        "补齐可被引用的权威来源",
        "分析平台已选来源和页面类型，补充官方证据并准备第三方可核验资料。",
        4,
        0.6,
        4,
        "目标 Prompt 的可见引用覆盖提高",
    ),
    "demand_not_validated": (
        "entity_fact",
        "先验证需求再决定是否建设内容",
        "使用搜索、社区、客服或销售证据确认问题真实存在，避免制造伪需求。",
        3,
        0.9,
        2,
        "至少获得两类独立需求来源，或明确停止该主题",
    ),
}


def _recommendation_id(finding_id: str) -> str:
    return f"recommendation-{sha256(finding_id.encode('utf-8')).hexdigest()[:16]}"


def plan_recommendations(
    findings: list[Finding],
    captures: list[CaptureEnvelope],
    *,
    repetitions: int = 3,
) -> list[Recommendation]:
    capture_keys = {item.sample_key for item in captures}
    recommendations: list[Recommendation] = []
    for finding in findings:
        evidence = [key for key in finding.evidence_sample_keys if key in capture_keys]
        if not evidence or not finding.prompt_keys or not finding.platforms:
            continue
        action_type, title, description, impact, controllability, effort, success = ACTION_MAP.get(
            finding.finding_type,
            (
                "entity_fact",
                "复核并修正品牌事实",
                "根据原始样本和来源核对事实、时效与适用边界。",
                3,
                0.8,
                2,
                "事实问题关闭并通过锁定 Prompt 复测",
            ),
        )
        score = round(impact * finding.confidence * controllability / effort, 2)
        recommendations.append(
            Recommendation(
                recommendation_id=_recommendation_id(finding.finding_id),
                finding_ids=[finding.finding_id],
                action_type=action_type,
                title=title,
                description=description,
                target_prompt_keys=finding.prompt_keys,
                evidence_sample_keys=evidence,
                priority_factors=PriorityFactors(
                    impact=impact,
                    confidence=finding.confidence,
                    controllability=controllability,
                    effort=effort,
                    score=score,
                ),
                success_metric=success,
                retest_contract=RetestContract(
                    prompt_keys=finding.prompt_keys,
                    platforms=finding.platforms,
                    repetitions=repetitions,
                ),
            )
        )
    return sorted(
        recommendations,
        key=lambda item: (-item.priority_factors.score, item.recommendation_id),
    )
