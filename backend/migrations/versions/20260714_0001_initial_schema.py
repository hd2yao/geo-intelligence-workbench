"""建立旧版 GEO 原型的初始可迁移 Schema。

Revision ID: 20260714_0001
Revises:
Create Date: 2026-07-14
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20260714_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def _column_names(table_name: str) -> set[str]:
    return {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns(table_name)
    }


def upgrade() -> None:
    if not _table_exists("brands"):
        op.create_table(
            "brands",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("aliases", sa.Text(), nullable=True),
            sa.Column("website", sa.String(length=500), nullable=True),
            sa.Column("industry", sa.String(length=100), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("selling_points", sa.Text(), nullable=True),
            sa.Column("target_users", sa.Text(), nullable=True),
            sa.Column("target_regions", sa.String(length=500), nullable=True),
            sa.Column("keywords", sa.Text(), nullable=True),
            sa.Column("authority_links", sa.Text(), nullable=True),
            sa.Column("ambiguity_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )

    if not _table_exists("ai_engines"):
        op.create_table(
            "ai_engines",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("provider", sa.String(length=50), nullable=False),
            sa.Column("base_url", sa.String(length=500), nullable=False),
            sa.Column("api_key", sa.String(length=500), nullable=False),
            sa.Column("model_id", sa.String(length=200), nullable=False),
            sa.Column("purpose", sa.String(length=50), nullable=False),
            sa.Column("max_tokens", sa.Integer(), nullable=False),
            sa.Column("temperature", sa.Float(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )

    if not _table_exists("competitors"):
        op.create_table(
            "competitors",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("aliases", sa.Text(), nullable=True),
            sa.Column("brand_id", sa.Integer(), nullable=False),
            sa.Column("website", sa.String(length=500), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if not _table_exists("question_groups"):
        op.create_table(
            "question_groups",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("brand_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if not _table_exists("questions"):
        op.create_table(
            "questions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("text", sa.Text(), nullable=False),
            sa.Column("intent_type", sa.String(length=50), nullable=False),
            sa.Column("priority", sa.Integer(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("verified_stable", sa.Boolean(), nullable=False),
            sa.Column("group_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["group_id"], ["question_groups.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if not _table_exists("check_tasks"):
        op.create_table(
            "check_tasks",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("brand_id", sa.Integer(), nullable=False),
            sa.Column("question_group_id", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=50), nullable=False),
            sa.Column("total_questions", sa.Integer(), nullable=False),
            sa.Column("completed_questions", sa.Integer(), nullable=False),
            sa.Column("total_platforms", sa.Integer(), nullable=False),
            sa.Column("engine_ids", sa.Text(), nullable=True),
            sa.Column("max_questions", sa.Integer(), nullable=True),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("estimated_cost", sa.Float(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
            sa.ForeignKeyConstraint(["question_group_id"], ["question_groups.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    else:
        columns = _column_names("check_tasks")
        if "engine_ids" not in columns:
            op.add_column("check_tasks", sa.Column("engine_ids", sa.Text(), nullable=True))
        if "max_questions" not in columns:
            op.add_column("check_tasks", sa.Column("max_questions", sa.Integer(), nullable=True))

    if not _table_exists("check_results"):
        op.create_table(
            "check_results",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("task_id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("engine_id", sa.Integer(), nullable=False),
            sa.Column("raw_answer", sa.Text(), nullable=False),
            sa.Column("model_version", sa.String(length=200), nullable=True),
            sa.Column("prompt_tokens", sa.Integer(), nullable=True),
            sa.Column("completion_tokens", sa.Integer(), nullable=True),
            sa.Column("total_tokens", sa.Integer(), nullable=True),
            sa.Column("latency_ms", sa.Integer(), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["engine_id"], ["ai_engines.id"]),
            sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
            sa.ForeignKeyConstraint(["task_id"], ["check_tasks.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "task_id",
                "question_id",
                "engine_id",
                name="uq_task_question_engine",
            ),
        )

    if not _table_exists("analysis_results"):
        op.create_table(
            "analysis_results",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("result_id", sa.Integer(), nullable=False),
            sa.Column("brand_mentioned", sa.Integer(), nullable=True),
            sa.Column("brand_mentions", sa.Integer(), nullable=True),
            sa.Column("brand_alias_hit", sa.String(length=200), nullable=True),
            sa.Column("brand_position", sa.String(length=50), nullable=True),
            sa.Column("brand_position_ratio", sa.Float(), nullable=True),
            sa.Column("competitor_mentions", sa.Text(), nullable=True),
            sa.Column("sentiment", sa.String(length=50), nullable=True),
            sa.Column("sentiment_score", sa.Float(), nullable=True),
            sa.Column("is_recommended", sa.Boolean(), nullable=True),
            sa.Column("recommendation_strength", sa.String(length=50), nullable=True),
            sa.Column("answer_summary", sa.Text(), nullable=True),
            sa.Column("improvement_suggestion", sa.Text(), nullable=True),
            sa.Column("missing_topics", sa.Text(), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("analysis_llm_version", sa.String(length=200), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["result_id"], ["check_results.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("result_id"),
        )

    if not _table_exists("geo_reports"):
        op.create_table(
            "geo_reports",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("task_id", sa.Integer(), nullable=False),
            sa.Column("brand_id", sa.Integer(), nullable=False),
            sa.Column("overall_score", sa.Float(), nullable=True),
            sa.Column("brand_hit_rate", sa.Float(), nullable=True),
            sa.Column("avg_position_score", sa.Float(), nullable=True),
            sa.Column("sentiment_score", sa.Float(), nullable=True),
            sa.Column("competitor_pressure_score", sa.Float(), nullable=True),
            sa.Column("coverage_stability_score", sa.Float(), nullable=True),
            sa.Column("total_questions", sa.Integer(), nullable=True),
            sa.Column("total_platforms", sa.Integer(), nullable=True),
            sa.Column("brand_hit_count", sa.Integer(), nullable=True),
            sa.Column("brand_miss_count", sa.Integer(), nullable=True),
            sa.Column("positive_count", sa.Integer(), nullable=True),
            sa.Column("neutral_count", sa.Integer(), nullable=True),
            sa.Column("negative_count", sa.Integer(), nullable=True),
            sa.Column("avg_brand_position", sa.String(length=50), nullable=True),
            sa.Column("platform_comparison", sa.Text(), nullable=True),
            sa.Column("competitor_analysis", sa.Text(), nullable=True),
            sa.Column("summary", sa.Text(), nullable=True),
            sa.Column("recommendations", sa.Text(), nullable=True),
            sa.Column("model_version", sa.String(length=200), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
            sa.ForeignKeyConstraint(["task_id"], ["check_tasks.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("task_id"),
        )

    if not _table_exists("score_history"):
        op.create_table(
            "score_history",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("brand_id", sa.Integer(), nullable=False),
            sa.Column("report_id", sa.Integer(), nullable=True),
            sa.Column("overall_score", sa.Float(), nullable=True),
            sa.Column("brand_hit_rate", sa.Float(), nullable=True),
            sa.Column("detected_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
            sa.ForeignKeyConstraint(["report_id"], ["geo_reports.id"]),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade() -> None:
    for table_name in (
        "score_history",
        "geo_reports",
        "analysis_results",
        "check_results",
        "check_tasks",
        "questions",
        "question_groups",
        "competitors",
        "ai_engines",
        "brands",
    ):
        if _table_exists(table_name):
            op.drop_table(table_name)

