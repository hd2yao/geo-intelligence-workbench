from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class GEOProject(Base):
    __tablename__ = "geo_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False, unique=True)
    default_region: Mapped[str | None] = mapped_column(String(120), default=None)
    default_language: Mapped[str] = mapped_column(String(40), nullable=False, default="zh-CN")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active")
    settings_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("geo_projects.id"), nullable=False)
    parent_run_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("analysis_runs.id"), default=None)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    run_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    current_stage: Mapped[str | None] = mapped_column(String(60), default=None)
    input_snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    data_sources: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (UniqueConstraint("project_id", "version", name="uq_analysis_run_project_version"),)


class AnalysisStage(Base):
    __tablename__ = "analysis_stages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("analysis_runs.id"), nullable=False)
    stage_key: Mapped[str] = mapped_column(String(60), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reason: Mapped[str | None] = mapped_column(Text, default=None)
    request_id: Mapped[str | None] = mapped_column(String(120), default=None)
    input_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    output_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)

    __table_args__ = (
        UniqueConstraint("analysis_run_id", "stage_key", name="uq_analysis_stage_run_key"),
        UniqueConstraint("idempotency_key", name="uq_analysis_stage_idempotency"),
    )


class EvidenceReuse(Base):
    __tablename__ = "evidence_reuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("analysis_runs.id"), nullable=False)
    source_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("analysis_runs.id"), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(60), nullable=False)
    evidence_key: Mapped[str] = mapped_column(String(200), nullable=False)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    freshness_checked_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint("analysis_run_id", "evidence_type", "evidence_key", name="uq_evidence_reuse_key"),
    )
