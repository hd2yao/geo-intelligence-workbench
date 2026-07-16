from typing import Literal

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


class AnalysisRunCreate(BaseModel):
    run_type: RunType
    parent_run_id: int | None = Field(default=None, gt=0)
    input_snapshot: dict = Field(default_factory=dict)
