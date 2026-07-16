from __future__ import annotations

from hashlib import sha256
import re

from app.core.contracts import CaptureEnvelope
from app.core.diagnostic_contracts import (
    AnswerClaim,
    CitationAssessment,
    SourceDocument,
)


_CLAIM_SPLIT = re.compile(r"[。！？!?；;\n]+")
_REFERENCE_MARKER = re.compile(r"\[cite:(\d{1,3})\]")
_NUMERIC_VALUE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:万|亿)?\s*(?:元|公里|千米|km|KM|%|％|秒|分钟|小时|座|次|家|个|项|年|月)"
)
_PUNCTUATION = re.compile(r"[\s，。！？；：、,.!?;:'\"“”‘’（）()\[\]【】<>《》—-]+")
_KEYWORDS = (
    "售价",
    "价格",
    "起售价",
    "换电",
    "充电",
    "续航",
    "服务",
    "支持",
    "空间",
    "安全",
    "销量",
    "交付",
    "推荐",
    "考虑",
    "排名",
    "第一",
    "领先",
    "风险",
    "故障",
    "保值",
    "智能驾驶",
    "辅助驾驶",
)


def _stable_id(prefix: str, value: str, *, length: int = 20) -> str:
    return f"{prefix}-{sha256(value.encode('utf-8')).hexdigest()[:length]}"


def _normalize(value: str) -> str:
    return _PUNCTUATION.sub("", value).lower()


def _numeric_values(value: str) -> list[str]:
    result = []
    for match in _NUMERIC_VALUE.finditer(value):
        normalized = re.sub(r"\s+", "", match.group(0))
        if normalized not in result:
            result.append(normalized)
    return result


def _claim_type(text: str) -> str:
    if any(token in text for token in ("推荐", "可考虑", "优先考虑", "适合选择")):
        return "recommendation"
    if any(token in text for token in ("售价", "价格", "元", "万元")):
        return "price"
    if any(token in text for token in ("对比", "相比", "更高", "更低", "优于")):
        return "comparison"
    if any(token in text for token in ("排名", "第一", "前十", "领先")):
        return "ranking"
    if any(token in text for token in ("风险", "故障", "投诉", "隐患")):
        return "risk"
    if any(token in text for token in ("支持", "具备", "可实现", "能力", "服务")):
        return "capability"
    return "fact"


def _inline_reference_markers(value: str) -> str:
    inlined = re.sub(
        r"-\s*\n\s*(\d{1,3})(?=\s*(?:\n|$|[。！？!?；;]))",
        lambda match: f" [cite:{match.group(1)}]",
        value,
    )
    return re.sub(r"\s*\n\s*(?=\[cite:\d{1,3}\])", " ", inlined)


def extract_answer_claims(
    capture: CaptureEnvelope,
    *,
    brand_name: str,
    brand_aliases: list[str],
    competitors: list[str],
) -> list[AnswerClaim]:
    """Split a captured answer into conservative, reviewable sentence-level claims."""
    answer_with_markers = _inline_reference_markers(capture.raw_answer)
    sentences = [
        part.strip(" ，,\t") for part in _CLAIM_SPLIT.split(answer_with_markers)
    ]
    sentences = [sentence for sentence in sentences if len(sentence) >= 4]
    claims: list[AnswerClaim] = []
    brand_terms = [brand_name, *brand_aliases]

    for index, sentence in enumerate(sentences, start=1):
        citation_orders = []
        for match in _REFERENCE_MARKER.finditer(sentence):
            order = int(match.group(1))
            if order not in citation_orders:
                citation_orders.append(order)
        sentence = _REFERENCE_MARKER.sub("", sentence).strip(" ，,-\t")
        if len(sentence) < 4:
            continue
        brand_related = any(term and term.lower() in sentence.lower() for term in brand_terms)
        mentioned_competitors = [name for name in competitors if name and name in sentence]
        subjects: list[str] = []
        if brand_related:
            subjects.append(brand_name)
        subjects.extend(name for name in mentioned_competitors if name not in subjects)
        claims.append(
            AnswerClaim(
                claim_id=_stable_id(
                    "claim",
                    f"{capture.sample_key}|{index}|{sentence}",
                ),
                sample_key=capture.sample_key,
                prompt_key=capture.prompt_key,
                text=sentence,
                subjects=subjects,
                claim_type=_claim_type(sentence),
                brand_related=brand_related,
                competitor_names=mentioned_competitors,
                numeric_values=_numeric_values(sentence),
                citation_orders=citation_orders,
                requires_citation=True,
            )
        )
    return claims


def _evidence_text(source: SourceDocument) -> str:
    if source.evidence_scope == "full_text" and source.content_text.strip():
        return source.content_text
    if source.evidence_scope == "visible_snippet" and source.visible_snippet.strip():
        return source.visible_snippet
    return ""


def _keywords(value: str) -> set[str]:
    return {keyword for keyword in _KEYWORDS if keyword in value}


def assess_claim_against_source(
    claim: AnswerClaim,
    source: SourceDocument,
) -> CitationAssessment:
    """Run a conservative lexical precheck; the result always requires review."""
    evidence = _evidence_text(source)
    normalized_claim = _normalize(claim.text)
    normalized_evidence = _normalize(evidence)
    reasons: list[str]
    confidence: float

    if not evidence:
        support_level = "unverified"
        reasons = ["来源没有可读取正文或平台可见摘要，不能判断是否支持该断言。"]
        confidence = 1.0
    else:
        subject_matches = [
            subject for subject in claim.subjects if _normalize(subject) in normalized_evidence
        ]
        numeric_matches = [
            value for value in claim.numeric_values if _normalize(value) in normalized_evidence
        ]
        evidence_numbers = _numeric_values(evidence)
        keyword_overlap = sorted(_keywords(claim.text) & _keywords(evidence))
        exact_match = bool(normalized_claim and normalized_claim in normalized_evidence)

        same_subject = not claim.subjects or bool(subject_matches)
        all_numbers_match = not claim.numeric_values or len(numeric_matches) == len(
            claim.numeric_values
        )
        price_conflict = (
            claim.claim_type == "price"
            and bool(claim.subjects)
            and same_subject
            and bool(claim.numeric_values)
            and not numeric_matches
            and bool(evidence_numbers)
            and bool(_keywords(evidence) & {"价格", "售价", "起售价"})
        )

        if price_conflict:
            support_level = "contradicted"
            reasons = [
                "来源涉及同一主体和价格口径，但出现了不同数值；需人工核对车型、配置与时间。"
            ]
            confidence = 0.82
        elif exact_match or (same_subject and all_numbers_match and bool(keyword_overlap)):
            support_level = "supported"
            reasons = ["来源覆盖断言主体、关键数值和至少一个关键语义要素。"]
            if keyword_overlap:
                reasons.append(f"共同要素：{'、'.join(keyword_overlap)}。")
            confidence = 0.86 if source.evidence_scope == "full_text" else 0.68
        elif same_subject and (bool(subject_matches) or bool(keyword_overlap)):
            support_level = "partial"
            missing = [
                value for value in claim.numeric_values if value not in numeric_matches
            ]
            reasons = ["来源与断言主体或部分语义相关，但没有覆盖全部关键要素。"]
            if missing:
                reasons.append(f"未匹配关键数值：{'、'.join(missing)}。")
            confidence = 0.72
        else:
            support_level = "unsupported"
            reasons = ["来源未匹配断言主体，且缺少足够的关键语义重合。"]
            confidence = 0.8

    return CitationAssessment(
        assessment_id=_stable_id("assessment", f"{claim.claim_id}|{source.page_id}"),
        claim_id=claim.claim_id,
        page_id=source.page_id,
        support_level=support_level,
        reasons=reasons,
        assessment_mode="deterministic",
        review_status="pending_review",
        evidence_scope=source.evidence_scope,
        confidence=confidence,
    )


def review_assessment(
    assessment: CitationAssessment,
    *,
    support_level: str,
    reason: str,
) -> CitationAssessment:
    return assessment.model_copy(
        update={
            "support_level": support_level,
            "reasons": [*assessment.reasons, reason],
            "assessment_mode": "manual",
            "review_status": "reviewed",
            "confidence": 1.0,
        }
    )
