from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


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
