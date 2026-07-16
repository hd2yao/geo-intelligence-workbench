from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from statistics import mean

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    SampleAnalysis,
)
from app.core.diagnostic_contracts import (
    AnswerClaim,
    CitationAssessment,
    CitationObservation,
    CompetitorDiagnosticSummary,
    ContentOpportunity,
    DiagnosticIssue,
    DiagnosticLayerSummary,
    DiagnosticReport,
    PromptDiagnosticSummary,
    SourceDocument,
    SourceInfluence,
    SourceObservationSummary,
    SourceTypeSummary,
)
from app.core.source_intelligence import canonicalize_url


_LAYERS = (
    "visibility",
    "factuality",
    "evidence",
    "stability",
    "competition",
    "governance_attribution",
)
_LAYER_LABELS = {
    "visibility": "可见性",
    "factuality": "事实性",
    "evidence": "证据性",
    "stability": "稳定性",
    "competition": "竞争性",
    "governance_attribution": "治理与归因",
}


def _report_id(
    brand: BrandInput,
    captures: list[CaptureEnvelope],
    source_summary: SourceObservationSummary,
) -> str:
    material = json.dumps(
        {
            "brand": brand.model_dump(mode="json"),
            "samples": sorted(item.sample_key for item in captures),
            "source_summary": source_summary.model_dump(mode="json"),
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return f"diagnostic-{sha256(material.encode('utf-8')).hexdigest()[:20]}"


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator * 100, 2)


def _format_percentage(value: float | None) -> str:
    return "无数据" if value is None else f"{value}%"


def _format_gap(value: float | None) -> str:
    return "无数据" if value is None else f"{value:+.2f}pp"


def _build_prompt_summaries(
    *,
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
    observations: list[CitationObservation],
    documents: list[SourceDocument],
    claims: list[AnswerClaim],
    assessments: list[CitationAssessment],
    issues: list[DiagnosticIssue],
) -> list[PromptDiagnosticSummary]:
    analysis_by_sample = {item.sample_key: item for item in analyses}
    document_by_url = {item.canonical_url: item for item in documents}
    linked_claim_ids = {item.claim_id for item in assessments}
    results = []
    for prompt_key in sorted({item.prompt_key for item in captures}):
        prompt_captures = [item for item in captures if item.prompt_key == prompt_key]
        prompt_analyses = [
            analysis_by_sample[item.sample_key]
            for item in prompt_captures
            if item.sample_key in analysis_by_sample
            and analysis_by_sample[item.sample_key].eligible
        ]
        prompt_observations = [
            item for item in observations if item.prompt_key == prompt_key
        ]
        prompt_claims = [item for item in claims if item.prompt_key == prompt_key]
        prompt_claim_ids = {item.claim_id for item in prompt_claims}
        prompt_assessments = [
            item for item in assessments if item.claim_id in prompt_claim_ids
        ]
        domains = Counter()
        pages = set()
        for observation in prompt_observations:
            document = document_by_url.get(canonicalize_url(observation.url))
            if document:
                domains[document.domain] += 1
                pages.add(document.page_id)
        leading_competitors = Counter(
            name
            for analysis in prompt_analyses
            for name, rank in analysis.competitor_mention_order_ranks.items()
            if rank <= 3
        )
        results.append(
            PromptDiagnosticSummary(
                prompt_key=prompt_key,
                prompt=prompt_captures[0].prompt,
                sample_count=len(prompt_captures),
                valid_sample_count=len(prompt_analyses),
                brand_mention_rate=_percentage(
                    sum(item.brand_mentioned is True for item in prompt_analyses),
                    len(prompt_analyses),
                ),
                brand_explicit_top3_rate=_percentage(
                    sum(item.top3 is True for item in prompt_analyses),
                    len(prompt_analyses),
                ),
                brand_first_mention_top3_rate=_percentage(
                    sum(item.mention_order_top3 is True for item in prompt_analyses),
                    len(prompt_analyses),
                ),
                brand_first_mention_top5_rate=_percentage(
                    sum(item.mention_order_top5 is True for item in prompt_analyses),
                    len(prompt_analyses),
                ),
                explicit_ranked_sample_count=sum(
                    item.has_ranked_list for item in prompt_analyses
                ),
                citation_occurrence_count=len(prompt_observations),
                unique_source_page_count=len(pages),
                unique_source_domain_count=len(domains),
                claim_count=len(prompt_claims),
                linked_claim_count=sum(
                    item.claim_id in linked_claim_ids for item in prompt_claims
                ),
                support_counts=dict(
                    sorted(Counter(item.support_level for item in prompt_assessments).items())
                ),
                leading_competitors=[
                    name
                    for name, _ in sorted(
                        leading_competitors.items(), key=lambda item: (-item[1], item[0])
                    )[:5]
                ],
                dominant_domains=[name for name, _ in domains.most_common(5)],
                issue_codes=sorted(
                    {
                        issue.issue_code
                        for issue in issues
                        if prompt_key in issue.prompt_keys
                    }
                ),
            )
        )
    return results


def _build_competitor_summaries(
    *,
    competitors: list[CompetitorCandidate],
    analyses: list[SampleAnalysis],
    claims: list[AnswerClaim],
    assessments: list[CitationAssessment],
    documents: list[SourceDocument],
    brand_first_top3_rate: float | None,
) -> list[CompetitorDiagnosticSummary]:
    eligible = [item for item in analyses if item.eligible]
    claim_by_id = {item.claim_id: item for item in claims}
    document_by_id = {item.page_id: item for item in documents}
    results = []
    for competitor in competitors:
        mentioned = [
            item for item in eligible if competitor.name in item.competitor_mentions
        ]
        explicit_ranks = [
            item.competitor_ranks[competitor.name]
            for item in eligible
            if competitor.name in item.competitor_ranks
        ]
        first_ranks = [
            item.competitor_mention_order_ranks[competitor.name]
            for item in eligible
            if competitor.name in item.competitor_mention_order_ranks
        ]
        competitor_claim_ids = {
            item.claim_id for item in claims if competitor.name in item.competitor_names
        }
        source_domains = sorted(
            {
                document_by_id[item.page_id].domain
                for item in assessments
                if item.claim_id in competitor_claim_ids and item.page_id in document_by_id
            }
        )
        first_top3_rate = _percentage(
            sum(rank <= 3 for rank in first_ranks), len(eligible)
        )
        results.append(
            CompetitorDiagnosticSummary(
                name=competitor.name,
                mentioned_samples=len(mentioned),
                mention_rate=_percentage(len(mentioned), len(eligible)),
                explicit_top3_rate=_percentage(
                    sum(rank <= 3 for rank in explicit_ranks), len(eligible)
                ),
                first_mention_top1_rate=_percentage(
                    sum(rank == 1 for rank in first_ranks), len(eligible)
                ),
                first_mention_top3_rate=first_top3_rate,
                first_mention_top5_rate=_percentage(
                    sum(rank <= 5 for rank in first_ranks), len(eligible)
                ),
                average_first_mention_rank=(
                    round(mean(first_ranks), 4) if first_ranks else None
                ),
                top3_gap_vs_brand_pp=(
                    round(first_top3_rate - brand_first_top3_rate, 2)
                    if first_top3_rate is not None and brand_first_top3_rate is not None
                    else None
                ),
                associated_source_domains=source_domains,
            )
        )
    return sorted(
        results,
        key=lambda item: (
            -(item.first_mention_top3_rate or 0),
            -(item.mention_rate or 0),
            item.name,
        ),
    )


def _build_source_type_summaries(
    *,
    observations: list[CitationObservation],
    documents: list[SourceDocument],
    assessments: list[CitationAssessment],
) -> list[SourceTypeSummary]:
    document_by_url = {item.canonical_url: item for item in documents}
    observations_by_type: dict[str, list[CitationObservation]] = defaultdict(list)
    documents_by_type: dict[str, list[SourceDocument]] = defaultdict(list)
    for document in documents:
        documents_by_type[document.source_type].append(document)
    for observation in observations:
        document = document_by_url.get(canonicalize_url(observation.url))
        if document:
            observations_by_type[document.source_type].append(observation)
    assessments_by_page: dict[str, list[CitationAssessment]] = defaultdict(list)
    for assessment in assessments:
        assessments_by_page[assessment.page_id].append(assessment)
    weak_levels = {"partial", "unsupported", "contradicted", "unverified"}
    results = []
    for source_type, group_documents in documents_by_type.items():
        group_observations = observations_by_type.get(source_type, [])
        group_assessments = [
            assessment
            for document in group_documents
            for assessment in assessments_by_page.get(document.page_id, [])
        ]
        results.append(
            SourceTypeSummary(
                source_type=source_type,
                page_count=len(group_documents),
                citation_occurrence_count=len(group_observations),
                unique_sample_count=len(
                    {item.sample_key for item in group_observations}
                ),
                unique_prompt_count=len(
                    {item.prompt_key for item in group_observations}
                ),
                full_text_count=sum(
                    item.evidence_scope == "full_text" for item in group_documents
                ),
                snippet_only_count=sum(
                    item.evidence_scope == "visible_snippet"
                    for item in group_documents
                ),
                supported_claim_count=sum(
                    item.support_level == "supported" for item in group_assessments
                ),
                weak_claim_count=sum(
                    item.support_level in weak_levels for item in group_assessments
                ),
            )
        )
    return sorted(
        results,
        key=lambda item: (-item.citation_occurrence_count, -item.page_count, item.source_type),
    )


def build_diagnostic_report(
    *,
    brand: BrandInput,
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
    competitors: list[CompetitorCandidate],
    observations: list[CitationObservation],
    documents: list[SourceDocument],
    source_summary: SourceObservationSummary,
    claims: list[AnswerClaim],
    assessments: list[CitationAssessment],
    issues: list[DiagnosticIssue],
    opportunities: list[ContentOpportunity],
) -> DiagnosticReport:
    layer_summaries = []
    for layer in _LAYERS:
        layer_issues = [issue for issue in issues if issue.layer == layer]
        layer_summaries.append(
            DiagnosticLayerSummary(
                layer=layer,
                issue_count=len(layer_issues),
                critical_high_count=sum(
                    issue.severity in {"critical", "high"} for issue in layer_issues
                ),
                observed_count=sum(
                    issue.evidence_kind == "observed" for issue in layer_issues
                ),
                inferred_count=sum(
                    issue.evidence_kind == "inferred" for issue in layer_issues
                ),
                issue_codes=sorted({issue.issue_code for issue in layer_issues}),
            )
        )

    valid_analyses = [item for item in analyses if item.eligible]
    valid_samples = len(valid_analyses)
    first_ranks = [
        item.brand_mention_order_rank
        for item in valid_analyses
        if item.brand_mention_order_rank is not None
    ]
    brand_first_top3_rate = _percentage(
        sum(item.mention_order_top3 is True for item in valid_analyses), valid_samples
    )
    brand_first_top5_rate = _percentage(
        sum(item.mention_order_top5 is True for item in valid_analyses), valid_samples
    )
    high_issues = [issue for issue in issues if issue.severity in {"critical", "high"}]
    summary = (
        f"本次诊断包含 {valid_samples}/{len(captures)} 个有效样本、"
        f"{source_summary.citation_occurrence_count} 次引用观察、"
        f"{source_summary.unique_url_count} 个规范化页面和 {len(claims)} 条回答断言。"
        f"共识别 {len(high_issues)} 个高优先级问题、"
        f"{sum(item.priority == 'P0' for item in opportunities)} 个 P0 证据任务。"
    )
    assessment_counts = Counter(item.support_level for item in assessments)
    pending = sorted(
        item.assessment_id
        for item in assessments
        if item.review_status == "pending_review"
    )
    linked_claim_ids = {item.claim_id for item in assessments}
    prompt_summaries = _build_prompt_summaries(
        captures=captures,
        analyses=analyses,
        observations=observations,
        documents=documents,
        claims=claims,
        assessments=assessments,
        issues=issues,
    )
    competitor_summaries = _build_competitor_summaries(
        competitors=competitors,
        analyses=analyses,
        claims=claims,
        assessments=assessments,
        documents=documents,
        brand_first_top3_rate=brand_first_top3_rate,
    )
    source_type_summaries = _build_source_type_summaries(
        observations=observations,
        documents=documents,
        assessments=assessments,
    )
    return DiagnosticReport(
        report_id=_report_id(brand, captures, source_summary),
        brand_name=brand.name,
        executive_summary=summary,
        sample_count=len(captures),
        valid_sample_count=valid_samples,
        prompt_count=len({item.prompt_key for item in captures}),
        platforms=sorted({item.platform for item in captures}),
        source_summary=source_summary,
        claim_count=len(claims),
        linked_claim_count=len(linked_claim_ids),
        claim_link_rate=_percentage(len(linked_claim_ids), len(claims)),
        full_text_source_count=sum(
            item.evidence_scope == "full_text" for item in documents
        ),
        snippet_only_source_count=sum(
            item.evidence_scope == "visible_snippet" for item in documents
        ),
        unavailable_source_count=sum(
            item.evidence_scope in {"metadata_only", "none"} for item in documents
        ),
        brand_mention_rate=_percentage(
            sum(item.brand_mentioned is True for item in valid_analyses), valid_samples
        ),
        brand_explicit_top3_rate=_percentage(
            sum(item.top3 is True for item in valid_analyses), valid_samples
        ),
        brand_first_mention_top3_rate=brand_first_top3_rate,
        brand_first_mention_top5_rate=brand_first_top5_rate,
        brand_average_first_mention_rank=(
            round(mean(first_ranks), 4) if first_ranks else None
        ),
        assessment_counts=dict(sorted(assessment_counts.items())),
        review_queue_count=len(pending),
        review_queue_ids=pending,
        layer_summaries=layer_summaries,
        prompt_summaries=prompt_summaries,
        competitor_summaries=competitor_summaries,
        source_type_summaries=source_type_summaries,
        p0_opportunity_count=sum(item.priority == "P0" for item in opportunities),
        p1_opportunity_count=sum(item.priority == "P1" for item in opportunities),
        limitations=[
            "观察事实与推断分开：报告只描述网页端可见回答、引用和公开正文，不声称知道平台内部检索或重排机制。",
            "确定性声明支持判断全部进入待复核队列；链接存在不等于正文支持断言。",
            "只有解析到显式引用序号的声明才自动建立引用边；没有声明级标记的回答不强行做样本内笛卡尔匹配。",
            "内容和信源机会是可检验假设，不承诺平台收录、引用或排名提升。",
        ],
    )


def render_diagnostic_markdown(
    *,
    report: DiagnosticReport,
    issues: list[DiagnosticIssue],
    opportunities: list[ContentOpportunity],
    assessments: list[CitationAssessment],
    influences: list[SourceInfluence],
    claims: list[AnswerClaim],
    documents: list[SourceDocument],
) -> str:
    source = report.source_summary
    lines = [
        f"# {report.brand_name} GEO 深度诊断报告",
        "",
        report.executive_summary,
        "",
        "## 测量与信源口径",
        "",
        f"- 样本：{report.valid_sample_count}/{report.sample_count} 个有效",
        f"- Prompt：{report.prompt_count} 个",
        f"- 平台：{'、'.join(report.platforms) or '无'}",
        f"- 引用观察：{source.citation_occurrence_count} 次",
        f"- 原始 URL / 规范化页面：{source.unique_raw_url_count} / {source.unique_url_count}",
        f"- 唯一域名 / 发布主体：{source.unique_domain_count} / {source.unique_publisher_count}",
        (
            f"- 正文 / 仅可见摘要 / 无正文：{report.full_text_source_count} / "
            f"{report.snippet_only_source_count} / {report.unavailable_source_count}"
        ),
        (
            f"- 声明级显式引用覆盖：{report.linked_claim_count}/{report.claim_count} "
            f"({_format_percentage(report.claim_link_rate)})"
        ),
        (
            f"- 品牌提及率：{_format_percentage(report.brand_mention_rate)}；显式榜单 Top3："
            f"{_format_percentage(report.brand_explicit_top3_rate)}；首次出现顺序 Top3 / Top5："
            f"{_format_percentage(report.brand_first_mention_top3_rate)} / "
            f"{_format_percentage(report.brand_first_mention_top5_rate)}"
        ),
        "- 口径提示：重复引用不会被当成新的独立信源。",
        "- 排名口径：显式榜单排名只解析编号/项目列表；首次出现顺序只代表文本中的实体先后，不等同推荐排名。",
        "",
        "## 逐问题诊断",
        "",
    ]
    for item in report.prompt_summaries:
        lines.extend(
            [
                f"### {item.prompt_key} · {item.prompt}",
                "",
                (
                    f"- 有效样本 {item.valid_sample_count}/{item.sample_count}；品牌提及 "
                    f"{_format_percentage(item.brand_mention_rate)}；显式榜单 Top3 "
                    f"{_format_percentage(item.brand_explicit_top3_rate)}；"
                    f"首次出现顺序 Top3 / Top5 "
                    f"{_format_percentage(item.brand_first_mention_top3_rate)} / "
                    f"{_format_percentage(item.brand_first_mention_top5_rate)}"
                ),
                (
                    f"- 引用 {item.citation_occurrence_count} 次，覆盖 "
                    f"{item.unique_source_page_count} 个页面 / {item.unique_source_domain_count} 个域名；"
                    f"声明显式关联 {item.linked_claim_count}/{item.claim_count}"
                ),
                f"- 前排竞品：{'、'.join(item.leading_competitors) or '无'}",
                f"- 高频域名：{'、'.join(item.dominant_domains) or '无'}",
                f"- 触发问题：{'、'.join(item.issue_codes) or '无规则命中'}",
                "",
            ]
        )

    lines.extend(["## 竞品可见性对比", ""])
    lines.append(
        "以下 Top3 均为首次出现顺序，差值单位为百分点；不能直接解释为平台真实排序权重。"
    )
    lines.append("")
    for item in report.competitor_summaries[:20]:
        lines.append(
            f"- {item.name}：提及 {_format_percentage(item.mention_rate)}，"
            f"首次顺序 Top1 / Top3 / Top5 "
            f"{_format_percentage(item.first_mention_top1_rate)} / "
            f"{_format_percentage(item.first_mention_top3_rate)} / "
            f"{_format_percentage(item.first_mention_top5_rate)}，相对品牌 Top3 "
            f"{_format_gap(item.top3_gap_vs_brand_pp)}；关联域名 "
            f"{len(item.associated_source_domains)} 个。"
        )
    lines.append("")

    lines.extend(["## 信源类型结构", ""])
    for item in report.source_type_summaries:
        lines.append(
            f"- {item.source_type}：{item.page_count} 个页面 / "
            f"{item.citation_occurrence_count} 次引用，覆盖 {item.unique_sample_count} 个样本 / "
            f"{item.unique_prompt_count} 个问题；正文 {item.full_text_count}，"
            f"仅摘要 {item.snippet_only_count}，支持 {item.supported_claim_count}，"
            f"弱支持 {item.weak_claim_count}。"
        )
    lines.extend(
        [
            "",
        "## 六层诊断（观察事实与推断分开）",
        "",
        ]
    )
    for summary in report.layer_summaries:
        lines.extend(
            [
                f"### {_LAYER_LABELS[summary.layer]}",
                "",
                (
                    f"问题 {summary.issue_count} 个；观察事实 {summary.observed_count} 个；"
                    f"证据约束下的推断 {summary.inferred_count} 个。"
                ),
                "",
            ]
        )
        layer_issues = [issue for issue in issues if issue.layer == summary.layer]
        if not layer_issues:
            lines.extend(["- 当前数据未触发规则；不等于不存在问题。", ""])
            continue
        for issue in layer_issues:
            lines.append(
                f"- [{issue.severity.upper()} / {issue.evidence_kind}] {issue.title}：{issue.detail}"
            )
        lines.append("")

    lines.extend(["## 声明级引用支持", ""])
    counts = Counter(item.support_level for item in assessments)
    lines.append(
        "- "
        + "；".join(
            f"{level} {counts.get(level, 0)}"
            for level in (
                "supported",
                "partial",
                "unsupported",
                "contradicted",
                "unverified",
            )
        )
    )
    lines.append(f"- 待人工复核：{report.review_queue_count} 条")
    lines.append("- 只有链接而没有正文或可见摘要时，一律记为 unverified。")
    lines.append("")

    claim_by_id = {claim.claim_id: claim for claim in claims}
    document_by_id = {document.page_id: document for document in documents}
    assessments_by_claim: dict[str, list[CitationAssessment]] = {}
    for assessment in assessments:
        assessments_by_claim.setdefault(assessment.claim_id, []).append(assessment)

    def overlap_score(claim: AnswerClaim, document: SourceDocument) -> int:
        evidence = document.content_text or document.visible_snippet
        claim_chars = {char for char in claim.text if "\u4e00" <= char <= "\u9fff"}
        evidence_chars = {char for char in evidence if "\u4e00" <= char <= "\u9fff"}
        return len(claim_chars & evidence_chars)

    representative_rows = []
    weak_levels = {"contradicted", "unsupported", "partial", "unverified"}
    for claim in sorted(
        (item for item in claims if item.brand_related),
        key=lambda item: (item.sample_key, item.claim_id),
    ):
        candidates = [
            item
            for item in assessments_by_claim.get(claim.claim_id, [])
            if item.support_level in weak_levels and item.page_id in document_by_id
        ]
        if not candidates:
            continue
        selected = max(
            candidates,
            key=lambda item: (
                overlap_score(claim, document_by_id[item.page_id]),
                item.support_level == "contradicted",
                item.support_level == "unsupported",
                item.page_id,
            ),
        )
        representative_rows.append((claim, selected, document_by_id[selected.page_id]))
        if len(representative_rows) >= 30:
            break

    lines.extend(["### 代表性品牌声明—来源复核队列", ""])
    if not representative_rows:
        lines.append("- 当前没有触发弱支持规则的品牌声明。")
    for claim, assessment, document in representative_rows:
        claim_text = claim.text.replace("|", "¦").replace("\n", " ")
        if len(claim_text) > 180:
            claim_text = claim_text[:177] + "..."
        lines.append(
            f"- [{assessment.support_level}] `{claim.sample_key}` {claim_text}；"
            f"来源：{document.publisher}（{document.domain}）；"
            f"理由：{' '.join(assessment.reasons)}"
        )
    lines.append("")

    lines.extend(["## 高影响信源", ""])
    domain_influences = sorted(
        (item for item in influences if item.scope == "domain"),
        key=lambda item: (-item.unique_sample_count, -item.citation_occurrence_count, item.source_key),
    )
    if not domain_influences:
        lines.append("- 当前没有可归一化的引用域名。")
    for item in domain_influences[:20]:
        lines.append(
            f"- {item.source_key}：{item.citation_occurrence_count} 次引用，"
            f"覆盖 {item.unique_sample_count} 个样本 / {item.unique_prompt_count} 个问题；"
            f"品牌关联 {item.brand_association_count}，竞品关联 {item.competitor_association_count}，"
            f"弱支持 {item.weak_claim_count}。"
        )
    lines.append("")

    lines.extend(["## 内容与信源机会", ""])
    if not opportunities:
        lines.append("- 当前证据不足以生成内容任务；先补齐需求与诊断证据。")
    for opportunity in opportunities:
        lines.extend(
            [
                f"### [{opportunity.priority}] {opportunity.title}",
                "",
                opportunity.rationale,
                "",
                f"- 目标 Prompt：{'、'.join(opportunity.target_prompt_keys)}",
                f"- 资产类型：{opportunity.asset_type}",
                f"- 推荐信源：{'、'.join(opportunity.recommended_source_types)}",
                f"- 复测：{opportunity.success_metric}",
                "",
            ]
        )

    lines.extend(["## 限制", ""])
    lines.extend(f"- {limitation}" for limitation in report.limitations)
    return "\n".join(lines).rstrip() + "\n"
