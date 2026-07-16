from datetime import datetime
from pydantic import BaseModel, Field


# Task
class TaskCreate(BaseModel):
    brand_id: int
    question_group_id: int
    engine_ids: list[int] = Field(default=[1])
    max_questions: int = Field(default=50, ge=1, le=200)


class TaskResponse(BaseModel):
    id: int
    brand_id: int
    question_group_id: int
    status: str
    total_questions: int
    completed_questions: int
    total_platforms: int
    estimated_cost: float | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class TaskDetailResponse(TaskResponse):
    brand_name: str | None = None
    group_name: str | None = None
    progress_percent: float | None = None
    report_id: int | None = None


# CheckResult
class CheckResultResponse(BaseModel):
    id: int
    task_id: int
    question_id: int
    engine_id: int
    raw_answer: str
    model_version: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int | None
    error_message: str | None
    created_at: datetime
    # 分析结果（如果有）
    analysis: "AnalysisResultResponse | None" = None
    # 关联数据
    question_text: str | None = None
    engine_name: str | None = None

    class Config:
        from_attributes = True


# AnalysisResult
class AnalysisResultResponse(BaseModel):
    brand_mentioned: bool | None
    brand_mentions: int | None
    brand_alias_hit: str | None
    brand_position: str | None  # first|middle|last|not_found
    brand_position_ratio: float | None
    competitor_mentions: dict | None  # {"竞品A": 2, "竞品B": 1}
    sentiment: str | None  # positive|neutral|negative|not_found
    sentiment_score: float | None  # -1.0 to 1.0
    is_recommended: bool | None
    recommendation_strength: str | None  # strong|moderate|weak|none
    answer_summary: str | None
    improvement_suggestion: str | None
    missing_topics: str | None
    reason: str | None
    analysis_llm_version: str | None
    created_at: datetime

    class Config:
        from_attributes = True


# Report
class ReportResponse(BaseModel):
    id: int
    task_id: int
    brand_id: int
    overall_score: float | None
    brand_hit_rate: float | None
    avg_position_score: float | None
    sentiment_score: float | None
    competitor_pressure_score: float | None
    coverage_stability_score: float | None
    total_questions: int | None
    total_platforms: int | None
    brand_hit_count: int | None
    brand_miss_count: int | None
    positive_count: int | None
    neutral_count: int | None
    negative_count: int | None
    avg_brand_position: str | None
    platform_comparison: dict | None
    competitor_analysis: dict | None
    summary: str | None
    recommendations: list | None
    created_at: datetime

    class Config:
        from_attributes = True


# ScoreHistory
class ScoreHistoryResponse(BaseModel):
    id: int
    brand_id: int
    overall_score: float | None
    brand_hit_rate: float | None
    detected_at: datetime

    class Config:
        from_attributes = True


# 修复前向引用
CheckResultResponse.model_rebuild()
