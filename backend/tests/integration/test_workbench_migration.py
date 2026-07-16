from pathlib import Path

from alembic import command
from sqlalchemy import create_engine, inspect

from tests.integration.test_migrations import make_config


def test_workbench_migration_upgrades_and_downgrades(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'workbench.db'}"
    config = make_config(database_url)
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {"geo_projects", "analysis_runs", "analysis_stages", "evidence_reuses"} <= tables
    assert "analysis_run_id" in {column["name"] for column in inspector.get_columns("experiments_v1")}
    assert "sample_role" in {column["name"] for column in inspector.get_columns("experiments_v1")}

    command.downgrade(config, "20260715_0003")
    inspector = inspect(engine)
    assert "geo_projects" not in set(inspector.get_table_names())
    assert "analysis_run_id" not in {
        column["name"] for column in inspector.get_columns("experiments_v1")
    }
    assert "sample_role" not in {
        column["name"] for column in inspector.get_columns("experiments_v1")
    }
    engine.dispose()
