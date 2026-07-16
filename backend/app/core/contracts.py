from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GeoDataSource(str, Enum):
    BROWSER_NATIVE = "browser_native"
    AI_API = "ai_api"
    SEARCH_API = "search_api"
    MANUAL_IMPORT = "manual_import"
    REFERENCE_IMPORT = "reference_import"
    DEMO = "demo"


class BrandInput(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    aliases: list[str] = Field(default_factory=list)
    website: str = Field(min_length=1, max_length=500)
    market: str = Field(min_length=1, max_length=120)
    language: str = Field(min_length=1, max_length=40)
    products: list[str] = Field(default_factory=list)
    personas: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)


class SourceRecord(StrictModel):
    source_id: str = Field(min_length=1, max_length=160)
    source_type: Literal[
        "own",
        "earned",
        "community",
        "ai_observed",
        "reference",
        "user_provided",
        "search_result",
    ]
    url: str = Field(min_length=1, max_length=2000)
    title: str = Field(min_length=1, max_length=500)
    evidence_excerpt: str = ""
    status: Literal["reachable", "restricted", "unreachable", "pending"] = "pending"
    captured_at: datetime | None = None


class FactCandidate(StrictModel):
    subject: str = Field(min_length=1, max_length=300)
    predicate: str = Field(min_length=1, max_length=300)
    value: str = Field(min_length=1)
    source_ids: list[str] = Field(default_factory=list)
    status: Literal["candidate", "approved", "rejected", "conflicted"] = "candidate"
    confidence: float = Field(default=0.5, ge=0, le=1)
    valid_from: datetime | None = None
    valid_until: datetime | None = None

    @model_validator(mode="after")
    def approved_fact_has_source(self) -> "FactCandidate":
        if self.status == "approved" and not self.source_ids:
            raise ValueError("批准事实必须绑定来源")
        return self


class ResearchGap(StrictModel):
    gap_type: Literal[
        "fact_conflict",
        "fact_missing_source",
        "source_unreachable",
        "market_boundary_missing",
    ]
    detail: str = Field(min_length=1)
    fact_keys: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)


class CompetitorCandidate(StrictModel):
    name: str = Field(min_length=1, max_length=300)
    aliases: list[str] = Field(default_factory=list)
    origin: Literal["seeded", "discovered", "observed"]
    relationship: Literal["direct", "indirect", "partner", "irrelevant", "unknown"] = "unknown"
    review_status: Literal["pending", "confirmed", "rejected"] = "pending"
    ai_answer_overlap: float = Field(default=0, ge=0, le=1)
    search_overlap: float = Field(default=0, ge=0, le=1)
    semantic_similarity: float = Field(default=0, ge=0, le=1)
    market_overlap: float = Field(default=0, ge=0, le=1)
    source_diversity: float = Field(default=0, ge=0, le=1)
    candidate_score: float = Field(default=0, ge=0, le=1)
    score_is_market_share: bool = False


class PromptCandidate(StrictModel):
    stable_key: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1)
    standalone_rewrite: str = Field(min_length=1)
    intent: Literal[
        "pain_discovery",
        "category_discovery",
        "selection_criteria",
        "scenario_recommendation",
        "comparison_alternative",
        "trust_risk",
        "brand_validation",
        "decision_action",
    ]
    journey_stage: Literal["awareness", "consideration", "decision", "validation"]
    persona: str = Field(min_length=1)
    topic_cluster: str = Field(min_length=1)
    market: str = Field(min_length=1)
    language: str = Field(min_length=1)
    business_weight: int = Field(ge=1, le=5)
    source_type: Literal["brand_intake", "fact", "source", "competitor", "mixed"]
    source_refs: list[str] = Field(min_length=1)
    brand_leakage: bool
    rationale: str = Field(min_length=1)


class DemandSignal(StrictModel):
    signal_id: str = Field(min_length=1, max_length=160)
    prompt_key: str = Field(min_length=1, max_length=160)
    source_type: Literal[
        "search_result",
        "search_suggestion",
        "community",
        "customer_support",
        "sales",
        "ai_observed",
        "user_research",
    ]
    source_ref: str = Field(min_length=1, max_length=2000)
    observed_text: str = Field(min_length=1)
    status: Literal["candidate", "confirmed", "rejected"] = "candidate"
    strength: int = Field(ge=1, le=5)


class DemandAssessment(StrictModel):
    prompt_key: str = Field(min_length=1)
    status: Literal["validated", "insufficient_evidence", "no_evidence"]
    confirmed_signal_count: int = Field(ge=0)
    source_type_count: int = Field(ge=0)
    confirmed_signal_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    can_create_content_opportunity: bool
    rule_version: str = "demand-v1"


class CitationRecord(StrictModel):
    title: str = ""
    url: str = Field(min_length=1, max_length=2000)
    visible_snippet: str = ""
    order: int = Field(default=1, ge=1)


CaptureStatus = Literal[
    "valid",
    "auth_required",
    "challenge_required",
    "rate_limited",
    "search_not_available",
    "answer_timeout",
    "empty_answer",
    "parser_failure",
    "navigation_failure",
    "user_cancelled",
]


class CaptureEnvelope(StrictModel):
    sample_key: str = Field(min_length=1, max_length=200)
    prompt_key: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1)
    platform: str = Field(min_length=1, max_length=120)
    data_source: GeoDataSource
    repetition: int = Field(ge=1)
    status: CaptureStatus
    raw_answer: str = ""
    search_requested: bool = False
    search_observed: bool = False
    citations: list[CitationRecord] = Field(default_factory=list)
    model_label: str | None = None
    region: str | None = None
    language: str | None = None
    answer_uri: str | None = None
    capture_uri: str | None = None
    supersedes_uri: str | None = None
    correction_reason: str | None = None
    screenshot_uri: str | None = None
    html_uri: str | None = None
    parser_version: str = "v1"
    collector_version: str = "v1"
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def valid_capture_has_answer(self) -> "CaptureEnvelope":
        if self.status == "valid" and not self.raw_answer.strip():
            raise ValueError("有效样本必须包含回答")
        return self


class SampleAnalysis(StrictModel):
    sample_key: str = Field(min_length=1)
    eligible: bool
    brand_mentioned: bool | None
    brand_mentions: int = Field(default=0, ge=0)
    brand_rank: int | None = Field(default=None, ge=1)
    brand_mention_order_rank: int | None = Field(default=None, ge=1)
    has_ranked_list: bool = False
    top1: bool | None = None
    top3: bool | None = None
    top5: bool | None = None
    mention_order_top1: bool | None = None
    mention_order_top3: bool | None = None
    mention_order_top5: bool | None = None
    recommended: bool | None = None
    competitor_mentions: dict[str, int] = Field(default_factory=dict)
    competitor_ranks: dict[str, int] = Field(default_factory=dict)
    competitor_mention_order_ranks: dict[str, int] = Field(default_factory=dict)
    citation_count: int = Field(default=0, ge=0)
    citation_domains: list[str] = Field(default_factory=list)
    canonical_citation_urls: list[str] = Field(default_factory=list)
    search_observed: bool = False
    quality_flags: list[str] = Field(default_factory=list)


class MetricResult(StrictModel):
    metric_key: str = Field(min_length=1, max_length=120)
    definition_version: str = "v1"
    numerator: float = 0
    denominator: int = Field(ge=0)
    value: float | None = None
    sample_count: int = Field(ge=0)
    excluded_count: int = Field(ge=0)
    quality_flags: list[str] = Field(default_factory=list)


class Finding(StrictModel):
    finding_id: str = Field(min_length=1, max_length=160)
    finding_type: Literal[
        "data_quality_issue",
        "visibility_gap",
        "competitor_dominance",
        "decision_evidence_gap",
        "citation_gap",
        "source_authority_gap",
        "fact_error",
        "fact_missing",
        "content_format_gap",
        "technical_discovery_gap",
        "category_whitespace",
        "demand_not_validated",
        "instability",
    ]
    severity: Literal["critical", "high", "medium", "low", "opportunity"]
    title: str = Field(min_length=1)
    detail: str = Field(min_length=1)
    prompt_keys: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    evidence_sample_keys: list[str] = Field(min_length=1)
    competitor_names: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    observed_pattern: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class PriorityFactors(StrictModel):
    impact: int = Field(ge=1, le=5)
    confidence: float = Field(ge=0, le=1)
    controllability: float = Field(ge=0, le=1)
    effort: int = Field(ge=1, le=5)
    score: float = Field(ge=0)


class RetestContract(StrictModel):
    prompt_keys: list[str] = Field(min_length=1)
    platforms: list[str] = Field(min_length=1)
    repetitions: int = Field(ge=1)
    comparison_mode: Literal["locked_baseline"] = "locked_baseline"


class Recommendation(StrictModel):
    recommendation_id: str = Field(min_length=1)
    finding_ids: list[str] = Field(min_length=1)
    action_type: Literal[
        "measurement_quality",
        "entity_fact",
        "owned_site",
        "content_evidence",
        "external_authority",
    ]
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    target_prompt_keys: list[str] = Field(min_length=1)
    evidence_sample_keys: list[str] = Field(min_length=1)
    priority_factors: PriorityFactors
    success_metric: str = Field(min_length=1)
    retest_contract: RetestContract


class MeasurementContract(StrictModel):
    data_sources: list[GeoDataSource] = Field(min_length=1)
    platforms: list[str] = Field(min_length=1)
    prompt_count: int = Field(ge=1)
    repetitions: int = Field(ge=1)
    planned_samples: int = Field(ge=1)
    valid_samples: int = Field(ge=0)
    failed_samples: int = Field(ge=0)


class EvidenceIndexEntry(StrictModel):
    prompt_key: str
    platform: str
    repetition: int
    status: CaptureStatus
    data_source: GeoDataSource


class CoreReport(StrictModel):
    report_id: str = Field(min_length=1)
    brand: BrandInput
    executive_summary: str = Field(min_length=1)
    measurement_contract: MeasurementContract
    metrics: list[MetricResult]
    findings: list[Finding]
    recommendations: list[Recommendation]
    evidence_index: dict[str, EvidenceIndexEntry]
    limitations: list[str] = Field(default_factory=list)
