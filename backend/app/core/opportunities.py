from __future__ import annotations

from hashlib import sha256

from app.core.diagnostic_contracts import (
    AnswerClaim,
    ContentOpportunity,
    DiagnosticIssue,
    SourceDocument,
)


_MAPPINGS = {
    "fact_conflict": {
        "asset_type": "correction",
        "priority": "P0",
        "title": "建立可追溯的事实纠偏页",
        "source_types": ["official", "regulatory", "research"],
        "requirements": [
            "统一主体、产品版本、配置、地区和生效时间后再发布。",
            "关键数值必须绑定官网或监管等一手来源，并保留更新时间。",
            "对冲突来源逐条说明口径差异，不删除不利证据。",
        ],
    },
    "citation_support_weak": {
        "asset_type": "owned_fact_page",
        "priority": "P0",
        "title": "补齐可被逐条核验的品牌事实页",
        "source_types": ["official", "regulatory", "research", "media"],
        "requirements": [
            "把每个核心断言拆成单一事实，并提供日期、适用范围和原始证据。",
            "社区内容不能单独升级为品牌事实，必须增加一手或独立第三方佐证。",
            "页面需能被公开访问，正文中直接出现实体名、关键数值和限定条件。",
        ],
    },
    "official_source_absence": {
        "asset_type": "owned_fact_page",
        "priority": "P0",
        "title": "建设品牌一手事实与实体页",
        "source_types": ["official", "regulatory", "research"],
        "requirements": [
            "补齐品牌、产品、能力、价格和服务边界的稳定实体描述。",
            "所有高风险事实标注发布日期、生效范围和更新责任人。",
            "重要结论尽量增加独立第三方交叉验证。",
        ],
    },
    "competitor_source_dominance": {
        "asset_type": "external_media",
        "priority": "P1",
        "title": "进入高影响第三方信源的比较议题",
        "source_types": ["review", "media", "research", "partner"],
        "requirements": [
            "围绕目标 Prompt 提供可复核的独立比较方法、样本和原始数据。",
            "优先覆盖已观察到的高影响内容形态，但不照抄竞品结论。",
            "品牌观点与独立评价必须分开标注，避免把软文当第三方证据。",
        ],
    },
    "brand_absent_competitor_present": {
        "asset_type": "comparison_evidence",
        "priority": "P1",
        "title": "补齐目标场景下的比较证据",
        "source_types": ["official", "review", "research", "media"],
        "requirements": [
            "使用与竞品相同的场景和决策维度描述品牌适用边界。",
            "每个优势与限制都绑定可核验事实，不只写营销形容词。",
            "同步准备一手事实页和可供独立第三方复核的数据包。",
        ],
    },
    "brand_present_not_top3": {
        "asset_type": "comparison_evidence",
        "priority": "P1",
        "title": "强化进入决策前排所需的差异证据",
        "source_types": ["official", "review", "research", "media"],
        "requirements": [
            "分析前排竞品被采用的决策维度、证据形态和来源组合。",
            "针对品牌真实优势提供同口径、可比较、带限制条件的数据。",
            "不得用主观排名替代独立评测或原始事实。",
        ],
    },
    "source_concentration": {
        "asset_type": "external_media",
        "priority": "P1",
        "title": "扩展独立信源类型并降低单域依赖",
        "source_types": ["media", "review", "research", "partner", "community"],
        "requirements": [
            "新增信源必须覆盖现有问题缺口，而不是重复转载相同稿件。",
            "分别建设研究、评测、合作伙伴和真实体验证据。",
            "持续监测新增唯一发布主体和问题覆盖，而非只看 URL 数。",
        ],
    },
    "answer_instability": {
        "asset_type": "knowledge_base",
        "priority": "P2",
        "title": "整理稳定、可版本化的核心知识资产",
        "source_types": ["official", "research", "media"],
        "requirements": [
            "将重复回答中不稳定的事实维度整理为版本化知识条目。",
            "先排除采样失败、时点差异和 Prompt 漂移，再归因内容缺口。",
            "对每个条目保留变更时间与来源。",
        ],
    },
}


def _opportunity_id(issue: DiagnosticIssue, asset_type: str) -> str:
    material = f"{issue.issue_id}|{asset_type}|{'|'.join(issue.prompt_keys)}"
    return f"opportunity-{sha256(material.encode('utf-8')).hexdigest()[:20]}"


def plan_content_opportunities(
    *,
    issues: list[DiagnosticIssue],
    claims: list[AnswerClaim],
    documents: list[SourceDocument],
    platforms: list[str],
    repetitions: int,
) -> list[ContentOpportunity]:
    """Translate evidenced diagnosis issues into bounded content/source work."""
    claim_by_id = {claim.claim_id: claim for claim in claims}
    document_by_id = {document.page_id: document for document in documents}
    results: list[ContentOpportunity] = []
    for issue in issues:
        mapping = _MAPPINGS.get(issue.issue_code)
        if mapping is None or not issue.prompt_keys:
            continue

        related_claims = [
            claim_by_id[claim_id]
            for claim_id in issue.claim_ids
            if claim_id in claim_by_id
        ]
        if not related_claims:
            related_claims = [
                claim
                for claim in claims
                if claim.prompt_key in issue.prompt_keys
                and (
                    not issue.sample_keys or claim.sample_key in issue.sample_keys
                )
            ]
        related_documents = [
            document_by_id[source_id]
            for source_id in issue.source_ids
            if source_id in document_by_id
        ]
        requirements = list(mapping["requirements"])
        if any(document.source_type == "community" for document in related_documents):
            community_warning = (
                "社区内容不能单独升级为品牌事实，必须由一手或独立来源交叉验证。"
            )
            if community_warning not in requirements:
                requirements.append(community_warning)

        results.append(
            ContentOpportunity(
                opportunity_id=_opportunity_id(issue, mapping["asset_type"]),
                priority=mapping["priority"],
                asset_type=mapping["asset_type"],
                title=mapping["title"],
                rationale=(
                    f"由诊断 {issue.issue_code} 触发：{issue.detail} "
                    "该任务补的是可验证信息与信源覆盖，不把相关性推断写成平台内部机制。"
                ),
                issue_ids=[issue.issue_id],
                target_prompt_keys=sorted(set(issue.prompt_keys)),
                target_claims=[claim.text for claim in related_claims],
                evidence_requirements=requirements,
                recommended_source_types=mapping["source_types"],
                evidence_sample_keys=sorted(set(issue.sample_keys)),
                evidence_claim_ids=sorted(
                    {claim.claim_id for claim in related_claims}
                ),
                evidence_source_ids=sorted(set(issue.source_ids)),
                success_metric=(
                    "锁定同一 Prompt、平台与重复次数后，复测相关断言的人工复核支持率、"
                    "品牌可见性和独立发布主体覆盖，并与当前基线逐项比较。"
                ),
                retest_platforms=sorted(set(platforms)),
                retest_repetitions=repetitions,
                limitations=[
                    "内容与信源建设不承诺平台一定检索、引用或提升排名；结果只能通过锁定复测观察。"
                ],
            )
        )

    priority_order = {"P0": 0, "P1": 1, "P2": 2}
    return sorted(
        results,
        key=lambda item: (priority_order[item.priority], item.asset_type, item.opportunity_id),
    )
