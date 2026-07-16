from datetime import datetime
import json
from sqlalchemy import String, Text, Integer, Float, DateTime, ForeignKey, UniqueConstraint, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class CheckTask(Base):
    __tablename__ = "check_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    question_group_id: Mapped[int] = mapped_column(Integer, ForeignKey("question_groups.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending|running|completed|failed|partial
    total_questions: Mapped[int] = mapped_column(Integer, default=0)
    completed_questions: Mapped[int] = mapped_column(Integer, default=0)
    total_platforms: Mapped[int] = mapped_column(Integer, default=0)
    engine_ids: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of selected engine IDs
    max_questions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    estimated_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    brand: Mapped["Brand"] = relationship("Brand", back_populates="check_tasks")
    check_results: Mapped[list["CheckResult"]] = relationship(
        "CheckResult", back_populates="task", cascade="all, delete-orphan"
    )
    geo_report: Mapped["GEOReport | None"] = relationship(
        "GEOReport", back_populates="task", uselist=False
    )

    def get_engine_ids_list(self) -> list[int]:
        if not self.engine_ids:
            return []
        try:
            values = json.loads(self.engine_ids)
        except Exception:
            return []
        return [int(v) for v in values if str(v).isdigit()]


class CheckResult(Base):
    __tablename__ = "check_results"
    __table_args__ = (
        UniqueConstraint("task_id", "question_id", "engine_id", name="uq_task_question_engine"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("check_tasks.id"), nullable=False)
    question_id: Mapped[int] = mapped_column(Integer, ForeignKey("questions.id"), nullable=False)
    engine_id: Mapped[int] = mapped_column(Integer, ForeignKey("ai_engines.id"), nullable=False)
    raw_answer: Mapped[str] = mapped_column(Text, nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(200), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    task: Mapped["CheckTask"] = relationship("CheckTask", back_populates="check_results")
    analysis: Mapped["AnalysisResult | None"] = relationship(
        "AnalysisResult", back_populates="result", uselist=False, cascade="all, delete-orphan"
    )


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    result_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("check_results.id"), unique=True, nullable=False
    )
    # 规则分析（确定性）
    brand_mentioned: Mapped[bool | None] = mapped_column(Integer, nullable=True)
    brand_mentions: Mapped[int | None] = mapped_column(Integer, default=0)
    brand_alias_hit: Mapped[str | None] = mapped_column(String(200), nullable=True)
    brand_position: Mapped[str | None] = mapped_column(String(50), nullable=True)  # first|middle|last|not_found
    brand_position_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-1
    competitor_mentions: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    # LLM 分析（有一定随机性）
    sentiment: Mapped[str | None] = mapped_column(String(50), nullable=True)  # positive|neutral|negative|not_found
    sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # -1.0 to 1.0
    is_recommended: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    recommendation_strength: Mapped[str | None] = mapped_column(String(50), nullable=True)  # strong|moderate|weak|none
    answer_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 优化建议
    improvement_suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_topics: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis_llm_version: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    result: Mapped["CheckResult"] = relationship("CheckResult", back_populates="analysis")


class GEOReport(Base):
    __tablename__ = "geo_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("check_tasks.id"), unique=True, nullable=False
    )
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    # 综合评分
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-100
    brand_hit_rate: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-1
    avg_position_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-20
    sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-15
    competitor_pressure_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-15
    coverage_stability_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-10
    # 关键指标
    total_questions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_platforms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    brand_hit_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    brand_miss_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    positive_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    neutral_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    negative_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_brand_position: Mapped[str | None] = mapped_column(String(50), nullable=True)  # 前|中|后
    # 平台对比
    platform_comparison: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    # 竞品分析
    competitor_analysis: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    # 生成数据
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendations: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON 数组
    model_version: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    task: Mapped["CheckTask"] = relationship("CheckTask", back_populates="geo_report")


class ScoreHistory(Base):
    __tablename__ = "score_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    report_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("geo_reports.id"), nullable=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    brand_hit_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


from app.models.brand import Brand
from app.models.question import QuestionGroup, Question
from app.models.engine import AIEngine
