from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


RunType = Literal["reconnaissance", "diagnostic", "incremental"]
StageStatus = Literal[
    "pending",
    "running",
    "waiting_for_user",
    "blocked",
    "partial",
    "completed",
    "failed",
    "skipped",
]


class ProjectCreate(BaseModel):
    brand_name: str = Field(min_length=1, max_length=200)
    website: str | None = Field(default=None, max_length=500)
    region: str | None = Field(default=None, max_length=120)
    language: str = Field(default="zh-CN", max_length=40)

    @field_validator("brand_name")
    @classmethod
    def normalize_brand_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("品牌名称不能为空")
        return normalized


class ProjectUpdate(BaseModel):
    website: str | None = Field(default=None, max_length=500)
    region: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, max_length=40)
    industry: str | None = Field(default=None, max_length=200)
    target_users: list[str] | None = None
    competitors: list[str] | None = None
    source_scope: list[str] | None = None
    platforms: list[str] | None = None
    repetitions: int | None = Field(default=None, ge=1, le=10)


class AnalysisRunCreate(BaseModel):
    run_type: RunType
    parent_run_id: int | None = Field(default=None, gt=0)
    input_snapshot: dict = Field(default_factory=dict)


class IncrementalImpactPreview(BaseModel):
    parent_run_id: int = Field(gt=0)
    input_snapshot: dict = Field(default_factory=dict)


class IncrementalImpactResponse(BaseModel):
    affected_stages: list[str]
    reusable_stages: list[str]
    reasons: list[str]


class RunAssetLinkCreate(BaseModel):
    research_run_id: int | None = Field(default=None, gt=0)
    prompt_set_id: int | None = Field(default=None, gt=0)
    experiment_id: int | None = Field(default=None, gt=0)
    report_id: int | None = Field(default=None, gt=0)

    @field_validator("report_id")
    @classmethod
    def require_at_least_one_asset(cls, value: int | None, info):
        values = info.data
        if value is None and not any(
            values.get(key) for key in ("research_run_id", "prompt_set_id", "experiment_id")
        ):
            raise ValueError("至少提供一个运行资产")
        return value


class ResearchSourceImport(BaseModel):
    source_key: str = Field(min_length=1, max_length=160)
    source_type: str = Field(min_length=1, max_length=60)
    source_tier: Literal["official", "authoritative", "media", "community", "other"]
    url: str = Field(min_length=1, max_length=2000)
    title: str = Field(min_length=1, max_length=500)
    publisher: str = Field(min_length=1, max_length=240)
    status: Literal["reachable", "restricted", "unreachable", "pending"]
    evidence_excerpt: str = Field(min_length=1)
    captured_at: datetime


class ResearchFactImport(BaseModel):
    fact_key: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    subject: str = Field(min_length=1, max_length=300)
    predicate: str = Field(min_length=1, max_length=300)
    value: str = Field(min_length=1)
    source_ids: list[str] = Field(min_length=1)
    evidence_summary: str = Field(min_length=1)
    status: Literal["candidate", "approved", "rejected", "conflicted"] = "approved"
    confidence: int = Field(default=80, ge=0, le=100)
    valid_at: datetime | None = None


class ResearchDemandImport(BaseModel):
    signal_key: str = Field(min_length=1, max_length=160)
    channel: str = Field(min_length=1, max_length=80)
    theme: str = Field(min_length=1, max_length=160)
    user_language: str = Field(min_length=1)
    evidence_excerpt: str = Field(min_length=1)
    source_key: str = Field(min_length=1, max_length=160)
    strength: int = Field(default=3, ge=1, le=5)
    status: Literal["candidate", "confirmed", "rejected"] = "confirmed"


class ResearchCompetitorImport(BaseModel):
    competitor_name: str = Field(min_length=1, max_length=300)
    origin: Literal["seeded", "discovered", "observed"] = "discovered"
    relationship: Literal["direct", "indirect", "partner", "irrelevant", "unknown"] = "unknown"
    review_status: Literal["pending", "confirmed", "rejected"] = "pending"
    evidence_source_ids: list[str] = Field(min_length=1)
    rationale: str = Field(min_length=1)


class ResearchSnapshotImport(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    version: str = Field(min_length=1, max_length=60)
    acquisition_source: Literal["live_web_research", "public_web_research"]
    products: list[str] = Field(default_factory=list)
    personas: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=lambda: ["快速摸底"])
    sources: list[ResearchSourceImport] = Field(min_length=1)
    facts: list[ResearchFactImport] = Field(default_factory=list)
    demand_signals: list[ResearchDemandImport] = Field(default_factory=list)
    competitors: list[ResearchCompetitorImport] = Field(default_factory=list)
    gaps: list[dict[str, Any]] = Field(default_factory=list)
    scope: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def evidence_references_exist(self):
        source_keys = {item.source_key for item in self.sources}
        referenced = {
            source_id for fact in self.facts for source_id in fact.source_ids
        } | {item.source_key for item in self.demand_signals} | {
            source_id for item in self.competitors for source_id in item.evidence_source_ids
        }
        missing = sorted(referenced - source_keys)
        if missing:
            raise ValueError(f"研究资产引用了不存在的来源：{', '.join(missing)}")
        return self


class CheckpointCreate(BaseModel):
    reason: Literal["challenge_required", "authorization_required", "review_required"]


class StageResumeCreate(BaseModel):
    resolution: Literal["challenge_resolved", "authorization_completed", "review_completed"]


class ReportReviewCreate(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=1000)


class StageResponse(BaseModel):
    id: int
    stage_key: str
    position: int
    status: StageStatus
    progress: int
    reason: str | None = None
    request_id: str | None = None
    input_refs: list[str] = Field(default_factory=list)
    output_refs: list[str] = Field(default_factory=list)


class AnalysisRunResponse(BaseModel):
    id: int
    project_id: int
    parent_run_id: int | None
    version: int
    run_type: RunType
    status: StageStatus
    current_stage: str | None
    input_snapshot: dict[str, Any]
    data_sources: list[str]
    created_at: datetime
    stages: list[StageResponse]


class ProjectSummaryResponse(BaseModel):
    id: int
    brand_id: int
    brand_name: str
    website: str | None
    region: str | None
    language: str
    status: str
    data_source: Literal["live_web_research"]
    latest_run: AnalysisRunResponse | None = None


class ProjectDetailResponse(ProjectSummaryResponse):
    runs: list[AnalysisRunResponse]
    settings: dict[str, Any] = Field(default_factory=dict)
