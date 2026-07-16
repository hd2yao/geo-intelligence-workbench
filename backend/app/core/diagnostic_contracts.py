from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import Field

from app.core.contracts import StrictModel


SourceType = Literal[
    "official",
    "regulatory",
    "research",
    "media",
    "review",
    "community",
    "video",
    "partner",
    "encyclopedia",
    "aggregator",
    "competitor",
    "other",
]
AccessStatus = Literal[
    "pending",
    "reachable",
    "restricted",
    "unreachable",
    "unsupported",
    "too_large",
    "unsafe_url",
]
EvidenceScope = Literal["full_text", "visible_snippet", "metadata_only", "none"]


class CitationObservation(StrictModel):
    observation_id: str = Field(min_length=1, max_length=200)
    sample_key: str = Field(min_length=1, max_length=200)
    prompt_key: str = Field(min_length=1, max_length=200)
    platform: str = Field(min_length=1, max_length=120)
    repetition: int = Field(ge=1)
    citation_order: int = Field(ge=1)
    url: str = Field(min_length=1, max_length=4000)
    title: str = ""
    publisher: str = ""
    visible_snippet: str = ""
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SourceDocument(StrictModel):
    page_id: str = Field(min_length=1, max_length=160)
    url: str = Field(min_length=1, max_length=4000)
    canonical_url: str = Field(min_length=1, max_length=4000)
    domain: str = Field(min_length=1, max_length=500)
    publisher: str = Field(min_length=1, max_length=500)
    title: str = ""
    source_type: SourceType = "other"
    brand_owned: bool = False
    authority_tier: Literal["primary", "strong_secondary", "secondary", "unknown"] = (
        "unknown"
    )
    access_status: AccessStatus = "pending"
    evidence_scope: EvidenceScope = "metadata_only"
    visible_snippet: str = ""
    content_text: str = ""
    fetch_method: Literal[
        "not_fetched",
        "http_html",
        "http_text",
        "browser_visible",
        "manual_import",
        "reference_import",
    ] = "not_fetched"
    retrieved_at: datetime | None = None
    published_at: datetime | None = None
    content_hash: str | None = None
    content_type: str | None = None
    error_reason: str | None = None


class SourceObservationSummary(StrictModel):
    citation_occurrence_count: int = Field(ge=0)
    unique_raw_url_count: int = Field(ge=0)
    unique_url_count: int = Field(ge=0)
    unique_domain_count: int = Field(ge=0)
    unique_publisher_count: int = Field(ge=0)
    canonical_urls: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    publishers: list[str] = Field(default_factory=list)


class DemandPromptCoverage(StrictModel):
    signal_key: str = Field(min_length=1, max_length=160)
    theme: str = Field(min_length=1)
    user_language: str = Field(min_length=1)
    coverage_status: Literal["explicitly_covered", "not_explicitly_covered"]
    matched_prompt_keys: list[str] = Field(default_factory=list)
    matched_topic_groups: list[str] = Field(default_factory=list)
    rule_version: str = "explicit-topic-v1"


class ResearchDiagnosticCoverage(StrictModel):
    source_count: int = Field(ge=0)
    reachable_source_count: int = Field(ge=0)
    restricted_source_count: int = Field(ge=0)
    source_tier_counts: dict[str, int] = Field(default_factory=dict)
    source_type_counts: dict[str, int] = Field(default_factory=dict)
    fact_count: int = Field(ge=0)
    multi_source_fact_count: int = Field(ge=0)
    demand_signal_count: int = Field(ge=0)
    explicitly_covered_signal_count: int = Field(ge=0)
    explicit_signal_coverage_rate: float | None = Field(default=None, ge=0, le=100)
    competitor_count: int = Field(ge=0)
    confirmed_competitor_count: int = Field(ge=0)
    research_gap_count: int = Field(ge=0)
    ai_prompt_count: int = Field(ge=0)
    research_inventory_ready: bool
    demand_prompt_coverage: list[DemandPromptCoverage] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class AnswerClaim(StrictModel):
    claim_id: str = Field(min_length=1, max_length=200)
    sample_key: str = Field(min_length=1, max_length=200)
    prompt_key: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1)
    subjects: list[str] = Field(default_factory=list)
    claim_type: Literal[
        "recommendation",
        "comparison",
        "price",
        "capability",
        "ranking",
        "risk",
        "fact",
        "other",
    ] = "other"
    brand_related: bool = False
    competitor_names: list[str] = Field(default_factory=list)
    numeric_values: list[str] = Field(default_factory=list)
    citation_orders: list[int] = Field(default_factory=list)
    requires_citation: bool = True


class CitationAssessment(StrictModel):
    assessment_id: str = Field(min_length=1, max_length=200)
    claim_id: str = Field(min_length=1, max_length=200)
    page_id: str = Field(min_length=1, max_length=160)
    support_level: Literal[
        "supported",
        "partial",
        "unsupported",
        "contradicted",
        "unverified",
    ]
    reasons: list[str] = Field(min_length=1)
    assessment_mode: Literal["deterministic", "manual", "llm_review"]
    review_status: Literal["pending_review", "reviewed"]
    evidence_scope: EvidenceScope
    confidence: float = Field(ge=0, le=1)
    citation_observation_ids: list[str] = Field(default_factory=list)
    linkage_method: Literal[
        "explicit_marker", "adjacent_order", "sample_scope", "manual"
    ] = "sample_scope"


class SourceInfluence(StrictModel):
    scope: Literal["page", "domain", "publisher"]
    source_key: str = Field(min_length=1)
    citation_occurrence_count: int = Field(ge=0)
    unique_sample_count: int = Field(ge=0)
    unique_prompt_count: int = Field(ge=0)
    unique_platform_count: int = Field(ge=0)
    mean_citation_order: float | None = None
    brand_association_count: int = Field(default=0, ge=0)
    competitor_association_count: int = Field(default=0, ge=0)
    supported_claim_count: int = Field(default=0, ge=0)
    weak_claim_count: int = Field(default=0, ge=0)
    content_archetypes: list[str] = Field(default_factory=list)


class DiagnosticIssue(StrictModel):
    issue_id: str = Field(min_length=1, max_length=200)
    layer: Literal[
        "visibility",
        "factuality",
        "evidence",
        "stability",
        "competition",
        "governance_attribution",
    ]
    issue_code: str = Field(min_length=1, max_length=120)
    severity: Literal["critical", "high", "medium", "low", "opportunity"]
    evidence_kind: Literal["observed", "inferred"]
    title: str = Field(min_length=1)
    detail: str = Field(min_length=1)
    prompt_keys: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    sample_keys: list[str] = Field(default_factory=list)
    claim_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    competitor_names: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class ContentOpportunity(StrictModel):
    opportunity_id: str = Field(min_length=1, max_length=200)
    priority: Literal["P0", "P1", "P2"]
    asset_type: Literal[
        "owned_fact_page",
        "comparison_evidence",
        "faq",
        "knowledge_base",
        "external_media",
        "partner_evidence",
        "community_explainer",
        "case_study",
        "correction",
    ]
    title: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    issue_ids: list[str] = Field(min_length=1)
    target_prompt_keys: list[str] = Field(min_length=1)
    target_claims: list[str] = Field(default_factory=list)
    evidence_requirements: list[str] = Field(min_length=1)
    recommended_source_types: list[SourceType] = Field(min_length=1)
    evidence_sample_keys: list[str] = Field(default_factory=list)
    evidence_claim_ids: list[str] = Field(default_factory=list)
    evidence_source_ids: list[str] = Field(default_factory=list)
    success_metric: str = Field(min_length=1)
    retest_platforms: list[str] = Field(min_length=1)
    retest_repetitions: int = Field(ge=1)
    limitations: list[str] = Field(default_factory=list)


class DiagnosticLayerSummary(StrictModel):
    layer: Literal[
        "visibility",
        "factuality",
        "evidence",
        "stability",
        "competition",
        "governance_attribution",
    ]
    issue_count: int = Field(ge=0)
    critical_high_count: int = Field(ge=0)
    observed_count: int = Field(ge=0)
    inferred_count: int = Field(ge=0)
    issue_codes: list[str] = Field(default_factory=list)


class PromptDiagnosticSummary(StrictModel):
    prompt_key: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    sample_count: int = Field(ge=0)
    valid_sample_count: int = Field(ge=0)
    brand_mention_rate: float | None = Field(default=None, ge=0, le=100)
    brand_explicit_top3_rate: float | None = Field(default=None, ge=0, le=100)
    brand_first_mention_top3_rate: float | None = Field(default=None, ge=0, le=100)
    brand_first_mention_top5_rate: float | None = Field(default=None, ge=0, le=100)
    explicit_ranked_sample_count: int = Field(ge=0)
    citation_occurrence_count: int = Field(ge=0)
    unique_source_page_count: int = Field(ge=0)
    unique_source_domain_count: int = Field(ge=0)
    claim_count: int = Field(ge=0)
    linked_claim_count: int = Field(ge=0)
    support_counts: dict[str, int] = Field(default_factory=dict)
    leading_competitors: list[str] = Field(default_factory=list)
    dominant_domains: list[str] = Field(default_factory=list)
    issue_codes: list[str] = Field(default_factory=list)


class CompetitorDiagnosticSummary(StrictModel):
    name: str = Field(min_length=1)
    mentioned_samples: int = Field(ge=0)
    mention_rate: float | None = Field(default=None, ge=0, le=100)
    explicit_top3_rate: float | None = Field(default=None, ge=0, le=100)
    first_mention_top1_rate: float | None = Field(default=None, ge=0, le=100)
    first_mention_top3_rate: float | None = Field(default=None, ge=0, le=100)
    first_mention_top5_rate: float | None = Field(default=None, ge=0, le=100)
    average_first_mention_rank: float | None = Field(default=None, ge=1)
    top3_gap_vs_brand_pp: float | None = None
    associated_source_domains: list[str] = Field(default_factory=list)


class SourceTypeSummary(StrictModel):
    source_type: SourceType
    page_count: int = Field(ge=0)
    citation_occurrence_count: int = Field(ge=0)
    unique_sample_count: int = Field(ge=0)
    unique_prompt_count: int = Field(ge=0)
    full_text_count: int = Field(ge=0)
    snippet_only_count: int = Field(ge=0)
    supported_claim_count: int = Field(ge=0)
    weak_claim_count: int = Field(ge=0)


class DiagnosticReport(StrictModel):
    report_id: str = Field(min_length=1, max_length=200)
    brand_name: str = Field(min_length=1)
    executive_summary: str = Field(min_length=1)
    sample_count: int = Field(ge=0)
    valid_sample_count: int = Field(ge=0)
    prompt_count: int = Field(ge=0)
    platforms: list[str] = Field(default_factory=list)
    source_summary: SourceObservationSummary
    claim_count: int = Field(ge=0)
    linked_claim_count: int = Field(ge=0)
    claim_link_rate: float | None = Field(default=None, ge=0, le=100)
    full_text_source_count: int = Field(ge=0)
    snippet_only_source_count: int = Field(ge=0)
    unavailable_source_count: int = Field(ge=0)
    brand_mention_rate: float | None = Field(default=None, ge=0, le=100)
    brand_explicit_top3_rate: float | None = Field(default=None, ge=0, le=100)
    brand_first_mention_top3_rate: float | None = Field(default=None, ge=0, le=100)
    brand_first_mention_top5_rate: float | None = Field(default=None, ge=0, le=100)
    brand_average_first_mention_rank: float | None = Field(default=None, ge=1)
    assessment_counts: dict[str, int] = Field(default_factory=dict)
    review_queue_count: int = Field(ge=0)
    review_queue_ids: list[str] = Field(default_factory=list)
    layer_summaries: list[DiagnosticLayerSummary] = Field(min_length=6, max_length=6)
    prompt_summaries: list[PromptDiagnosticSummary] = Field(default_factory=list)
    competitor_summaries: list[CompetitorDiagnosticSummary] = Field(default_factory=list)
    source_type_summaries: list[SourceTypeSummary] = Field(default_factory=list)
    p0_opportunity_count: int = Field(ge=0)
    p1_opportunity_count: int = Field(ge=0)
    limitations: list[str] = Field(default_factory=list)
