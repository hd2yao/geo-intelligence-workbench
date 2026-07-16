from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PlatformConnector(Base):
    __tablename__ = "platform_connectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    connector_type: Mapped[str] = mapped_column(String(40), nullable=False)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    secret_ref: Mapped[str | None] = mapped_column(String(300), default=None)
    capabilities: Mapped[str] = mapped_column(Text, default="[]")
    note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PromptSetV1(Base):
    __tablename__ = "prompt_sets_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_run_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("analysis_runs.id"), default=None)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False, default="v1")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")
    research_goal: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PromptItemV1(Base):
    __tablename__ = "prompt_items_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prompt_set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prompt_sets_v1.id"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(String(60), nullable=False)
    journey_stage: Mapped[str] = mapped_column(String(40), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    rationale: Mapped[str | None] = mapped_column(Text, default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ResearchRunV1(Base):
    __tablename__ = "research_runs_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_run_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("analysis_runs.id"), default=None)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    version: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="in_progress")
    scope_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    gaps_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (UniqueConstraint("brand_id", "version", name="uq_research_run_brand_version"),)


class ResearchSourceV1(Base):
    __tablename__ = "research_sources_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("research_runs_v1.id"), nullable=False)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    source_key: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(60), nullable=False)
    source_tier: Mapped[str] = mapped_column(String(40), nullable=False)
    url: Mapped[str] = mapped_column(String(2000), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(240), default=None)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_hash: Mapped[str | None] = mapped_column(String(80), default=None)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)

    __table_args__ = (UniqueConstraint("research_run_id", "source_key", name="uq_research_source_key"),)


class ResearchFactV1(Base):
    __tablename__ = "research_facts_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("research_runs_v1.id"), nullable=False)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    fact_key: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    predicate: Mapped[str] = mapped_column(String(300), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="candidate")
    confidence: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    source_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    valid_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (UniqueConstraint("research_run_id", "fact_key", name="uq_research_fact_key"),)


class DemandSignalV1(Base):
    __tablename__ = "demand_signals_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("research_runs_v1.id"), nullable=False)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    signal_key: Mapped[str] = mapped_column(String(160), nullable=False)
    channel: Mapped[str] = mapped_column(String(80), nullable=False)
    theme: Mapped[str] = mapped_column(String(120), nullable=False)
    user_language: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("research_sources_v1.id"), default=None)
    strength: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="candidate")
    captured_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)

    __table_args__ = (UniqueConstraint("research_run_id", "signal_key", name="uq_demand_signal_key"),)


class CompetitorEvidenceV1(Base):
    __tablename__ = "competitor_evidence_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    research_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("research_runs_v1.id"), nullable=False)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    competitor_name: Mapped[str] = mapped_column(String(240), nullable=False)
    origin: Mapped[str] = mapped_column(String(40), nullable=False)
    relationship: Mapped[str] = mapped_column(String(40), nullable=False)
    review_status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    evidence_source_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    search_overlap: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    semantic_similarity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    market_overlap: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_diversity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (UniqueConstraint("research_run_id", "competitor_name", name="uq_competitor_evidence_name"),)


class PromptProvenanceV1(Base):
    __tablename__ = "prompt_provenance_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prompt_id: Mapped[int] = mapped_column(Integer, ForeignKey("prompt_items_v1.id"), nullable=False, unique=True)
    research_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("research_runs_v1.id"), nullable=False)
    source_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    fact_keys: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    demand_signal_keys: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    generation_reason: Mapped[str] = mapped_column(Text, nullable=False)


class ExperimentV1(Base):
    __tablename__ = "experiments_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_run_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("analysis_runs.id"), default=None)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    prompt_set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prompt_sets_v1.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False)
    sample_role: Mapped[str] = mapped_column(String(40), nullable=False, default="formal_baseline")
    platforms: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    planned_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SampleV1(Base):
    __tablename__ = "samples_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    experiment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("experiments_v1.id"), nullable=False
    )
    prompt_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prompt_items_v1.id"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(100), nullable=False)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False)
    repetition: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    raw_answer: Mapped[str] = mapped_column(Text, nullable=False)
    brand_mentioned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_citation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    competitor_mentions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    citations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    latency_ms: Mapped[int | None] = mapped_column(Integer, default=None)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InsightReportV1(Base):
    __tablename__ = "insight_reports_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_run_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("analysis_runs.id"), default=None)
    experiment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("experiments_v1.id"), nullable=False, unique=True
    )
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    measurement_contract: Mapped[str] = mapped_column(Text, nullable=False)
    funnel: Mapped[str] = mapped_column(Text, nullable=False)
    platform_metrics: Mapped[str] = mapped_column(Text, nullable=False)
    intent_metrics: Mapped[str] = mapped_column(Text, nullable=False)
    competitor_metrics: Mapped[str] = mapped_column(Text, nullable=False)
    source_domains: Mapped[str] = mapped_column(Text, nullable=False)
    findings: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class RecommendationV1(Base):
    __tablename__ = "recommendations_v1"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("insight_reports_v1.id"), nullable=False
    )
    phase: Mapped[str] = mapped_column(String(20), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    impact: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    controllability: Mapped[int] = mapped_column(Integer, nullable=False)
    effort: Mapped[int] = mapped_column(Integer, nullable=False)
    target_prompts: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    success_metric: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="todo")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
