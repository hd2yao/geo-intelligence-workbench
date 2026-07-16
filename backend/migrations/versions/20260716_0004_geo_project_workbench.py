"""增加 GEO 项目工作台、分析运行和阶段状态。

Revision ID: 20260716_0004
Revises: 20260715_0003
Create Date: 2026-07-16
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20260716_0004"
down_revision: str | None = "20260715_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "geo_projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("brand_id", sa.Integer(), nullable=False),
        sa.Column("default_region", sa.String(length=120), nullable=True),
        sa.Column("default_language", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("settings_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("brand_id"),
    )
    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("parent_run_id", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("run_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("current_stage", sa.String(length=60), nullable=True),
        sa.Column("input_snapshot", sa.Text(), nullable=False),
        sa.Column("data_sources", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["parent_run_id"], ["analysis_runs.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["geo_projects.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "version", name="uq_analysis_run_project_version"),
    )
    op.create_table(
        "analysis_stages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("analysis_run_id", sa.Integer(), nullable=False),
        sa.Column("stage_key", sa.String(length=60), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("request_id", sa.String(length=120), nullable=True),
        sa.Column("input_refs", sa.Text(), nullable=False),
        sa.Column("output_refs", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["analysis_run_id"], ["analysis_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("analysis_run_id", "stage_key", name="uq_analysis_stage_run_key"),
        sa.UniqueConstraint("idempotency_key", name="uq_analysis_stage_idempotency"),
    )
    op.create_table(
        "evidence_reuses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("analysis_run_id", sa.Integer(), nullable=False),
        sa.Column("source_run_id", sa.Integer(), nullable=False),
        sa.Column("evidence_type", sa.String(length=60), nullable=False),
        sa.Column("evidence_key", sa.String(length=200), nullable=False),
        sa.Column("decision", sa.String(length=40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("freshness_checked_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["analysis_run_id"], ["analysis_runs.id"]),
        sa.ForeignKeyConstraint(["source_run_id"], ["analysis_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("analysis_run_id", "evidence_type", "evidence_key", name="uq_evidence_reuse_key"),
    )
    for table_name in ("prompt_sets_v1", "research_runs_v1", "experiments_v1", "insight_reports_v1"):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.add_column(sa.Column("analysis_run_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                f"fk_{table_name}_analysis_run_id",
                "analysis_runs",
                ["analysis_run_id"],
                ["id"],
            )


def downgrade() -> None:
    for table_name in ("insight_reports_v1", "experiments_v1", "research_runs_v1", "prompt_sets_v1"):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.drop_constraint(f"fk_{table_name}_analysis_run_id", type_="foreignkey")
            batch_op.drop_column("analysis_run_id")
    op.drop_table("evidence_reuses")
    op.drop_table("analysis_stages")
    op.drop_table("analysis_runs")
    op.drop_table("geo_projects")
