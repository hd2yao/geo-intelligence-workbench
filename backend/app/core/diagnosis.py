from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from statistics import mean

from app.core.contracts import CaptureEnvelope, SampleAnalysis
from app.core.diagnostic_contracts import (
    AnswerClaim,
    CitationAssessment,
    CitationObservation,
    DiagnosticIssue,
    SourceDocument,
    SourceInfluence,
)
from app.core.source_intelligence import canonicalize_url


def _issue_id(code: str, keys: list[str]) -> str:
    material = f"{code}|{'|'.join(sorted(set(keys)))}"
    return f"issue-{sha256(material.encode('utf-8')).hexdigest()[:20]}"


def _content_archetype(title: str) -> str:
    mappings = (
        ("comparison", ("对比", "横评", "PK", "vs", "VS")),
        ("ranking", ("榜单", "排名", "TOP", "推荐")),
        ("guide", ("指南", "攻略", "怎么选", "选购")),
        ("risk", ("风险", "投诉", "故障", "争议")),
        ("research", ("报告", "研究", "白皮书", "数据")),
        ("news", ("发布", "宣布", "快讯", "新闻")),
        ("product", ("产品", "车型", "参数", "配置")),
        ("community", ("体验", "车主", "问答", "讨论")),
    )
    for archetype, tokens in mappings:
        if any(token in title for token in tokens):
            return archetype
    return "other"


def aggregate_source_influence(
    *,
    observations: list[CitationObservation],
    documents: list[SourceDocument],
    claims: list[AnswerClaim],
    assessments: list[CitationAssessment],
) -> list[SourceInfluence]:
    document_by_url = {document.canonical_url: document for document in documents}
    claim_by_id = {claim.claim_id: claim for claim in claims}
    claims_by_sample: dict[str, list[AnswerClaim]] = defaultdict(list)
    for claim in claims:
        claims_by_sample[claim.sample_key].append(claim)
    assessments_by_page: dict[str, list[CitationAssessment]] = defaultdict(list)
    for assessment in assessments:
        assessments_by_page[assessment.page_id].append(assessment)

    group_observations: dict[tuple[str, str], list[CitationObservation]] = defaultdict(list)
    group_documents: dict[tuple[str, str], set[str]] = defaultdict(set)
    for observation in observations:
        document = document_by_url.get(canonicalize_url(observation.url))
        if document is None:
            continue
        for scope, source_key in (
            ("page", document.page_id),
            ("domain", document.domain),
            ("publisher", document.publisher),
        ):
            key = (scope, source_key)
            group_observations[key].append(observation)
            group_documents[key].add(document.page_id)

    results: list[SourceInfluence] = []
    scope_order = {"page": 0, "domain": 1, "publisher": 2}
    for (scope, source_key), group in sorted(
        group_observations.items(),
        key=lambda item: (scope_order[item[0][0]], item[0][1]),
    ):
        related_claims: dict[str, AnswerClaim] = {}
        for observation in group:
            for claim in claims_by_sample.get(observation.sample_key, []):
                related_claims[claim.claim_id] = claim

        related_assessments: dict[str, CitationAssessment] = {}
        for page_id in group_documents[(scope, source_key)]:
            for assessment in assessments_by_page.get(page_id, []):
                related_assessments[assessment.assessment_id] = assessment

        document_titles = [
            document.title
            for document in documents
            if document.page_id in group_documents[(scope, source_key)]
        ]
        archetypes = sorted({_content_archetype(title) for title in document_titles})
        weak_levels = {"partial", "unsupported", "contradicted", "unverified"}
        results.append(
            SourceInfluence(
                scope=scope,
                source_key=source_key,
                citation_occurrence_count=len(group),
                unique_sample_count=len({item.sample_key for item in group}),
                unique_prompt_count=len({item.prompt_key for item in group}),
                unique_platform_count=len({item.platform for item in group}),
                mean_citation_order=round(mean(item.citation_order for item in group), 2),
                brand_association_count=sum(
                    claim.brand_related for claim in related_claims.values()
                ),
                competitor_association_count=sum(
                    bool(claim.competitor_names) for claim in related_claims.values()
                ),
                supported_claim_count=sum(
                    assessment.support_level == "supported"
                    for assessment in related_assessments.values()
                    if assessment.claim_id in claim_by_id
                ),
                weak_claim_count=sum(
                    assessment.support_level in weak_levels
                    for assessment in related_assessments.values()
                    if assessment.claim_id in claim_by_id
                ),
                content_archetypes=archetypes,
            )
        )
    return results


def generate_diagnostic_issues(
    *,
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
    observations: list[CitationObservation],
    documents: list[SourceDocument],
    claims: list[AnswerClaim],
    assessments: list[CitationAssessment],
    influences: list[SourceInfluence],
) -> list[DiagnosticIssue]:
    capture_by_sample = {capture.sample_key: capture for capture in captures}
    claim_by_id = {claim.claim_id: claim for claim in claims}
    document_by_url = {document.canonical_url: document for document in documents}

    def claim_ids_for_samples(sample_keys: list[str]) -> list[str]:
        selected = set(sample_keys)
        return sorted(
            claim.claim_id for claim in claims if claim.sample_key in selected
        )

    def source_ids_for_samples(sample_keys: list[str]) -> list[str]:
        selected = set(sample_keys)
        return sorted(
            {
                document_by_url[canonicalize_url(observation.url)].page_id
                for observation in observations
                if observation.sample_key in selected
                and canonicalize_url(observation.url) in document_by_url
            }
        )

    issues: list[DiagnosticIssue] = []

    absent_with_competitor = [
        analysis
        for analysis in analyses
        if analysis.eligible
        and analysis.brand_mentioned is False
        and bool(analysis.competitor_mentions)
    ]
    if absent_with_competitor:
        sample_keys = sorted(item.sample_key for item in absent_with_competitor)
        prompt_keys = sorted(
            {capture_by_sample[key].prompt_key for key in sample_keys if key in capture_by_sample}
        )
        competitors = sorted(
            {
                name
                for analysis in absent_with_competitor
                for name in analysis.competitor_mentions
            }
        )
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id("brand_absent_competitor_present", sample_keys),
                layer="visibility",
                issue_code="brand_absent_competitor_present",
                severity="high",
                evidence_kind="observed",
                title="品牌缺席而竞品出现",
                detail="在同一类问题的有效回答中，目标品牌未出现，但确认竞品已进入答案。",
                prompt_keys=prompt_keys,
                platforms=sorted(
                    {
                        capture_by_sample[key].platform
                        for key in sample_keys
                        if key in capture_by_sample
                    }
                ),
                sample_keys=sample_keys,
                claim_ids=claim_ids_for_samples(sample_keys),
                source_ids=source_ids_for_samples(sample_keys),
                competitor_names=competitors,
                confidence=1.0,
            )
        )

    brand_present = [
        analysis for analysis in analyses if analysis.eligible and analysis.brand_mentioned is True
    ]
    below_top3 = [
        analysis
        for analysis in brand_present
        if analysis.has_ranked_list and analysis.top3 is False
    ]
    if below_top3 and len(below_top3) / max(1, len(brand_present)) >= 0.5:
        sample_keys = sorted(item.sample_key for item in below_top3)
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id("brand_present_not_top3", sample_keys),
                layer="visibility",
                issue_code="brand_present_not_top3",
                severity="high",
                evidence_kind="observed",
                title="品牌被提及但未进入决策前排",
                detail="品牌在排序型回答中出现，但多数相关样本未进入前三，说明提及不等于优先推荐。",
                prompt_keys=sorted(
                    {capture_by_sample[key].prompt_key for key in sample_keys}
                ),
                platforms=sorted(
                    {capture_by_sample[key].platform for key in sample_keys}
                ),
                sample_keys=sample_keys,
                claim_ids=claim_ids_for_samples(sample_keys),
                source_ids=source_ids_for_samples(sample_keys),
                competitor_names=sorted(
                    {
                        name
                        for analysis in below_top3
                        for name in analysis.competitor_ranks
                    }
                ),
                confidence=1.0,
            )
        )

    missing_citations = [
        capture
        for capture in captures
        if capture.status == "valid" and capture.search_observed and not capture.citations
    ]
    if missing_citations:
        sample_keys = sorted(item.sample_key for item in missing_citations)
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id("citation_missing", sample_keys),
                layer="evidence",
                issue_code="citation_missing",
                severity="medium",
                evidence_kind="observed",
                title="搜索型回答没有可见引用",
                detail="平台显示已使用搜索，但采集结果中没有可见引用，不能完成来源归因。",
                prompt_keys=sorted({item.prompt_key for item in missing_citations}),
                platforms=sorted({item.platform for item in missing_citations}),
                sample_keys=sample_keys,
                confidence=1.0,
            )
        )

    weak_levels = {"partial", "unsupported", "contradicted", "unverified"}
    weak_assessments = [
        assessment for assessment in assessments if assessment.support_level in weak_levels
    ]
    if weak_assessments:
        weak_claims = [
            claim_by_id[item.claim_id]
            for item in weak_assessments
            if item.claim_id in claim_by_id
        ]
        sample_keys = sorted({claim.sample_key for claim in weak_claims})
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id(
                    "citation_support_weak",
                    [item.assessment_id for item in weak_assessments],
                ),
                layer="evidence",
                issue_code="citation_support_weak",
                severity=(
                    "critical"
                    if any(item.support_level == "contradicted" for item in weak_assessments)
                    else "high"
                ),
                evidence_kind="observed",
                title="引用未充分支持相邻断言",
                detail="至少一条引用仅部分相关、明显无关、存在冲突或因正文不可达而无法核验。",
                prompt_keys=sorted({claim.prompt_key for claim in weak_claims}),
                platforms=sorted(
                    {
                        capture_by_sample[claim.sample_key].platform
                        for claim in weak_claims
                        if claim.sample_key in capture_by_sample
                    }
                ),
                sample_keys=sample_keys,
                claim_ids=sorted({item.claim_id for item in weak_assessments}),
                source_ids=sorted({item.page_id for item in weak_assessments}),
                competitor_names=sorted(
                    {name for claim in weak_claims for name in claim.competitor_names}
                ),
                confidence=min(item.confidence for item in weak_assessments),
            )
        )

    contradictions = [
        item for item in assessments if item.support_level == "contradicted"
    ]
    if contradictions:
        conflict_claims = [
            claim_by_id[item.claim_id]
            for item in contradictions
            if item.claim_id in claim_by_id
        ]
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id(
                    "fact_conflict", [item.assessment_id for item in contradictions]
                ),
                layer="factuality",
                issue_code="fact_conflict",
                severity="critical",
                evidence_kind="inferred",
                title="回答断言与引用内容疑似冲突",
                detail="自动预检发现同一主体和口径存在不同数值，必须人工核对时间、版本和配置。",
                prompt_keys=sorted({claim.prompt_key for claim in conflict_claims}),
                platforms=sorted(
                    {
                        capture_by_sample[claim.sample_key].platform
                        for claim in conflict_claims
                        if claim.sample_key in capture_by_sample
                    }
                ),
                sample_keys=sorted({claim.sample_key for claim in conflict_claims}),
                claim_ids=sorted({item.claim_id for item in contradictions}),
                source_ids=sorted({item.page_id for item in contradictions}),
                confidence=min(item.confidence for item in contradictions),
            )
        )

    domain_influences = [item for item in influences if item.scope == "domain"]
    total_occurrences = sum(item.citation_occurrence_count for item in domain_influences)
    if total_occurrences >= 4 and domain_influences:
        dominant = max(domain_influences, key=lambda item: item.citation_occurrence_count)
        share = dominant.citation_occurrence_count / total_occurrences
        if share >= 0.7:
            source_ids = sorted(
                {
                    document.page_id
                    for document in documents
                    if document.domain == dominant.source_key
                }
            )
            issues.append(
                DiagnosticIssue(
                    issue_id=_issue_id("source_concentration", source_ids),
                    layer="governance_attribution",
                    issue_code="source_concentration",
                    severity="medium",
                    evidence_kind="observed",
                    title="引用来源集中度过高",
                    detail=(
                        f"域名 {dominant.source_key} 占 {share:.0%} 的引用观察，"
                        "当前结论对单一来源变化较敏感。"
                    ),
                    prompt_keys=sorted({item.prompt_key for item in observations}),
                    platforms=sorted({item.platform for item in observations}),
                    sample_keys=sorted({item.sample_key for item in observations}),
                    claim_ids=claim_ids_for_samples(
                        sorted({item.sample_key for item in observations})
                    ),
                    source_ids=source_ids,
                    confidence=1.0,
                )
            )

    brand_claims = [claim for claim in claims if claim.brand_related]
    cited_source_ids = {
        item.page_id for item in assessments if item.claim_id in {claim.claim_id for claim in brand_claims}
    }
    cited_documents = [
        document for document in documents if document.page_id in cited_source_ids
    ]
    if brand_claims and observations and not any(
        document.brand_owned or document.source_type == "official"
        for document in cited_documents
    ):
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id(
                    "official_source_absence", [claim.claim_id for claim in brand_claims]
                ),
                layer="governance_attribution",
                issue_code="official_source_absence",
                severity="medium",
                evidence_kind="inferred",
                title="品牌断言缺少一手事实源支撑",
                detail="当前品牌相关断言的可见引用中没有官网或明确的一手来源；这不证明平台未检索官网，但构成可见证据缺口。",
                prompt_keys=sorted({claim.prompt_key for claim in brand_claims}),
                platforms=sorted(
                    {
                        capture_by_sample[claim.sample_key].platform
                        for claim in brand_claims
                        if claim.sample_key in capture_by_sample
                    }
                ),
                sample_keys=sorted({claim.sample_key for claim in brand_claims}),
                claim_ids=sorted({claim.claim_id for claim in brand_claims}),
                source_ids=sorted(cited_source_ids),
                confidence=0.85,
            )
        )

    dominant_competitor_sources = [
        item
        for item in domain_influences
        if item.competitor_association_count > item.brand_association_count
        and item.competitor_association_count >= 2
    ]
    if dominant_competitor_sources:
        keys = [item.source_key for item in dominant_competitor_sources]
        competitor_names = sorted(
            {
                name
                for claim in claims
                if claim.competitor_names
                for name in claim.competitor_names
            }
        )
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id("competitor_source_dominance", keys),
                layer="competition",
                issue_code="competitor_source_dominance",
                severity="high",
                evidence_kind="inferred",
                title="高影响信源更常与竞品主张关联",
                detail="高频引用域名覆盖的竞品断言多于目标品牌断言，需要进一步核对其选题、证据形态和发布时间。",
                prompt_keys=sorted({claim.prompt_key for claim in claims}),
                platforms=sorted({item.platform for item in observations}),
                sample_keys=sorted({claim.sample_key for claim in claims}),
                claim_ids=sorted(
                    claim.claim_id for claim in claims if claim.competitor_names
                ),
                source_ids=sorted(
                    {
                        document.page_id
                        for document in documents
                        if document.domain in keys
                    }
                ),
                competitor_names=competitor_names,
                confidence=0.75,
            )
        )

    analyses_by_prompt_platform: dict[tuple[str, str], list[SampleAnalysis]] = defaultdict(list)
    for analysis in analyses:
        capture = capture_by_sample.get(analysis.sample_key)
        if analysis.eligible and capture:
            analyses_by_prompt_platform[(capture.prompt_key, capture.platform)].append(analysis)
    unstable_groups = []
    for (prompt_key, platform), group in analyses_by_prompt_platform.items():
        mention_values = {item.brand_mentioned for item in group}
        if len(group) >= 3 and mention_values == {False, True}:
            unstable_groups.append((prompt_key, platform, group))
    if unstable_groups:
        sample_keys = sorted(
            {item.sample_key for _, _, group in unstable_groups for item in group}
        )
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id("answer_instability", sample_keys),
                layer="stability",
                issue_code="answer_instability",
                severity="high",
                evidence_kind="observed",
                title="同一问题重复采样的品牌可见性不稳定",
                detail="锁定同一平台与 Prompt 后，重复回答中品牌有时出现、有时缺席，单次答案不足以代表稳定结果。",
                prompt_keys=sorted({key for key, _, _ in unstable_groups}),
                platforms=sorted({platform for _, platform, _ in unstable_groups}),
                sample_keys=sample_keys,
                confidence=1.0,
            )
        )

    unavailable = [
        document
        for document in documents
        if document.access_status
        in {"restricted", "unreachable", "unsupported", "too_large", "unsafe_url"}
        and document.evidence_scope == "none"
    ]
    if unavailable:
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id(
                    "evidence_unavailable", [item.page_id for item in unavailable]
                ),
                layer="governance_attribution",
                issue_code="evidence_unavailable",
                severity="medium",
                evidence_kind="observed",
                title="部分引用正文无法核验",
                detail="引用页面受限、不可达、格式不支持或超过读取上限，相关支持度只能保持无法核验。",
                prompt_keys=sorted({item.prompt_key for item in observations}),
                platforms=sorted({item.platform for item in observations}),
                sample_keys=sorted({item.sample_key for item in observations}),
                source_ids=sorted(item.page_id for item in unavailable),
                confidence=1.0,
            )
        )

    cited_urls = {canonicalize_url(item.url) for item in observations}
    cited_documents = [
        document for document in documents if document.canonical_url in cited_urls
    ]
    full_text_count = sum(
        document.evidence_scope == "full_text" for document in cited_documents
    )
    if cited_documents and full_text_count / len(cited_documents) < 0.5:
        issues.append(
            DiagnosticIssue(
                issue_id=_issue_id(
                    "source_body_coverage_low",
                    [item.page_id for item in cited_documents],
                ),
                layer="governance_attribution",
                issue_code="source_body_coverage_low",
                severity="high" if full_text_count == 0 else "medium",
                evidence_kind="observed",
                title="引用正文覆盖不足",
                detail=(
                    f"{len(cited_documents)} 个规范化引用页面中仅 {full_text_count} 个具备完整正文；"
                    "其余判断依赖平台可见摘要或元数据，不能视为完整内容审计。"
                ),
                prompt_keys=sorted({item.prompt_key for item in observations}),
                platforms=sorted({item.platform for item in observations}),
                sample_keys=sorted({item.sample_key for item in observations}),
                source_ids=sorted(item.page_id for item in cited_documents),
                confidence=1.0,
            )
        )

    required_claims = [claim for claim in claims if claim.requires_citation]
    linked_claim_ids = {assessment.claim_id for assessment in assessments}
    if len(required_claims) >= 5:
        linked_count = sum(claim.claim_id in linked_claim_ids for claim in required_claims)
        link_rate = linked_count / len(required_claims)
        if link_rate < 0.7:
            unlinked_claims = [
                claim for claim in required_claims if claim.claim_id not in linked_claim_ids
            ]
            issues.append(
                DiagnosticIssue(
                    issue_id=_issue_id(
                        "claim_linkage_coverage_low",
                        [claim.claim_id for claim in unlinked_claims],
                    ),
                    layer="evidence",
                    issue_code="claim_linkage_coverage_low",
                    severity="high" if link_rate < 0.5 else "medium",
                    evidence_kind="observed",
                    title="声明级引用关联覆盖不足",
                    detail=(
                        f"需要证据的 {len(required_claims)} 条声明中，仅 {linked_count} 条解析到显式引用序号。"
                        "未关联声明不会与样本内全部链接强行匹配，应等待更精确的页面标记或人工复核。"
                    ),
                    prompt_keys=sorted({claim.prompt_key for claim in unlinked_claims}),
                    platforms=sorted(
                        {
                            capture_by_sample[claim.sample_key].platform
                            for claim in unlinked_claims
                            if claim.sample_key in capture_by_sample
                        }
                    ),
                    sample_keys=sorted({claim.sample_key for claim in unlinked_claims}),
                    claim_ids=sorted(claim.claim_id for claim in unlinked_claims),
                    confidence=1.0,
                )
            )

    layer_order = {
        "visibility": 0,
        "factuality": 1,
        "evidence": 2,
        "stability": 3,
        "competition": 4,
        "governance_attribution": 5,
    }
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "opportunity": 4}
    return sorted(
        issues,
        key=lambda item: (
            layer_order[item.layer],
            severity_order[item.severity],
            item.issue_code,
        ),
    )
