from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


BACKEND_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_TABLES = {
    "brands",
    "competitors",
    "question_groups",
    "questions",
    "ai_engines",
    "check_tasks",
    "check_results",
    "analysis_results",
    "geo_reports",
    "score_history",
    "research_runs_v1",
    "research_sources_v1",
    "research_facts_v1",
    "demand_signals_v1",
    "competitor_evidence_v1",
    "prompt_provenance_v1",
}


def make_config(database_url: str) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def test_empty_database_can_upgrade_and_downgrade(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'migration.db'}"
    config = make_config(database_url)

    command.upgrade(config, "head")

    engine = create_engine(database_url)
    assert EXPECTED_TABLES.issubset(set(inspect(engine).get_table_names()))
    task_columns = {column["name"] for column in inspect(engine).get_columns("check_tasks")}
    assert {"engine_ids", "max_questions"}.issubset(task_columns)

    command.downgrade(config, "base")

    remaining_tables = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES.isdisjoint(remaining_tables)
    engine.dispose()


def test_existing_legacy_schema_can_be_adopted(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'legacy.db'}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE brands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(200) NOT NULL,
                aliases TEXT,
                website VARCHAR(500),
                industry VARCHAR(100),
                description TEXT,
                selling_points TEXT,
                target_users TEXT,
                target_regions VARCHAR(500),
                keywords TEXT,
                authority_links TEXT,
                ambiguity_notes TEXT,
                created_at DATETIME,
                updated_at DATETIME
            )
            """
        )

    command.upgrade(make_config(database_url), "head")

    assert EXPECTED_TABLES.issubset(set(inspect(engine).get_table_names()))
    engine.dispose()
