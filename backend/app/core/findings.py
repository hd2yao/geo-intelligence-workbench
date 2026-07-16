from __future__ import annotations

from hashlib import sha256

from app.core.contracts import CaptureEnvelope, Finding, MetricResult, SampleAnalysis


def _finding_id(finding_type: str, evidence: list[str]) -> str:
    raw = f"{finding_type}|{'|'.join(sorted(evidence))}"
    return f"finding-{sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def _metric_map(metrics: list[MetricResult]) -> dict[str, MetricResult]:
    return {item.metric_key: item for item in metrics}


def _build_finding(
    *,
    finding_type: str,
    severity: str,
    title: str,
    detail: str,
    captures: list[CaptureEnvelope],
    evidence: list[str],
    pattern: str,
    confidence: float,
) -> Finding:
    by_key = {item.sample_key: item for item in captures}
    evidence_captures = [by_key[key] for key in evidence if key in by_key]
    return Finding(
        finding_id=_finding_id(finding_type, evidence),
        finding_type=finding_type,
        severity=severity,
        title=title,
        detail=detail,
        prompt_keys=sorted({item.prompt_key for item in evidence_captures}),
        platforms=sorted({item.platform for item in evidence_captures}),
        evidence_sample_keys=evidence,
        observed_pattern=pattern,
        confidence=round(confidence, 2),
    )


def generate_findings(
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
    metrics: list[MetricResult],
    *,
    demand_validated: bool = True,
) -> list[Finding]:
    values = _metric_map(metrics)
    findings: list[Finding] = []
    failed = [item.sample_key for item in captures if item.status != "valid"]
    eligible = [item for item in analyses if item.eligible]

    answer_coverage = values["answer_coverage"].value or 0
    if failed and answer_coverage < 90:
        findings.append(
            _build_finding(
                finding_type="data_quality_issue",
                severity="high",
                title="采样质量不足",
                detail=f"计划样本的有效回答覆盖率为 {answer_coverage}%，失败样本不能作为品牌未命中。",
                captures=captures,
                evidence=failed,
                pattern="auth、challenge、timeout 或 parser 失败降低了可比较样本数",
                confidence=1.0,
            )
        )
    if not eligible:
        return findings

    if not demand_validated:
        evidence = [item.sample_key for item in eligible]
        findings.append(
            _build_finding(
                finding_type="demand_not_validated",
                severity="medium",
                title="需求尚未得到外部证据验证",
                detail="当前问题缺少搜索、社区、客服或销售证据，不应直接转换为内容机会。",
                captures=captures,
                evidence=evidence,
                pattern="有可分析回答，但没有独立需求信号",
                confidence=min(1.0, len(evidence) / 3),
            )
        )
        return findings

    mention_rate = values["brand_mention_rate"].value or 0
    top3 = values["top3_rate"]
    if mention_rate >= 70 and top3.denominator > 0 and (top3.value or 0) < 50:
        evidence = [
            item.sample_key
            for item in eligible
            if item.brand_mentioned and item.has_ranked_list and item.top3 is False
        ]
        if evidence:
            findings.append(
                _build_finding(
                    finding_type="decision_evidence_gap",
                    severity="high",
                    title="高提及但未进入优先推荐",
                    detail=f"品牌提及率为 {mention_rate}%，但 Top 3 仅为 {top3.value}%。",
                    captures=captures,
                    evidence=evidence,
                    pattern="品牌被看见，但在有序推荐列表中多数位于第三名之后",
                    confidence=min(1.0, len(evidence) / 3),
                )
            )

    if mention_rate < 40:
        evidence = [item.sample_key for item in eligible if item.brand_mentioned is False]
        if evidence:
            no_competitors = all(not item.competitor_mentions for item in eligible)
            finding_type = "category_whitespace" if no_competitors else "visibility_gap"
            findings.append(
                _build_finding(
                    finding_type=finding_type,
                    severity="opportunity" if no_competitors else "high",
                    title="品类问题存在品牌可见性空白" if no_competitors else "品牌在目标问题中可见性不足",
                    detail=f"品牌提及率为 {mention_rate}%，需要结合竞品与来源判断切入点。",
                    captures=captures,
                    evidence=evidence,
                    pattern="有效回答中目标品牌长期缺席",
                    confidence=min(1.0, len(evidence) / 3),
                )
            )
    else:
        capture_by_key = {item.sample_key: item for item in captures}
        prompt_keys = sorted(
            {
                capture_by_key[item.sample_key].prompt_key
                for item in eligible
                if item.sample_key in capture_by_key
            }
        )
        for prompt_key in prompt_keys:
            prompt_analyses = [
                item
                for item in eligible
                if item.sample_key in capture_by_key
                and capture_by_key[item.sample_key].prompt_key == prompt_key
            ]
            if len(prompt_analyses) < 2:
                continue
            prompt_mentions = sum(item.brand_mentioned is True for item in prompt_analyses)
            prompt_mention_rate = round(prompt_mentions / len(prompt_analyses) * 100, 2)
            if prompt_mention_rate >= 40:
                continue
            evidence = [
                item.sample_key
                for item in prompt_analyses
                if item.brand_mentioned is False
            ]
            if not evidence:
                continue
            no_competitors = all(not item.competitor_mentions for item in prompt_analyses)
            findings.append(
                _build_finding(
                    finding_type="category_whitespace" if no_competitors else "visibility_gap",
                    severity="opportunity" if no_competitors else "high",
                    title=(
                        "特定问题存在品类可见性空白"
                        if no_competitors
                        else "特定问题存在品牌可见性缺口"
                    ),
                    detail=(
                        f"Prompt {prompt_key} 的品牌提及率为 {prompt_mention_rate}%，"
                        "总体指标掩盖了该问题下的稳定缺席。"
                    ),
                    captures=captures,
                    evidence=evidence,
                    pattern="品牌总体可见，但在特定问题的有效回答中持续缺席",
                    confidence=min(1.0, len(evidence) / 3),
                )
            )

    citation_rate = values["citation_rate"].value or 0
    citation_evidence = [
        item.sample_key for item in eligible if item.search_observed and item.citation_count == 0
    ]
    if citation_evidence and citation_rate < 40:
        findings.append(
            _build_finding(
                finding_type="citation_gap",
                severity="medium",
                title="搜索已触发但可见引用不足",
                detail=f"引用覆盖率为 {citation_rate}%，需要检查平台能力和来源证据。",
                captures=captures,
                evidence=citation_evidence,
                pattern="已观察到联网搜索，但样本未提取到可见引用",
                confidence=min(1.0, len(citation_evidence) / 3),
            )
        )
    return findings
