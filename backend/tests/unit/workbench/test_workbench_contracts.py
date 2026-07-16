import pytest
from pydantic import ValidationError

from app.schemas.workbench import AnalysisRunCreate, ProjectCreate


def test_project_create_requires_only_a_trimmed_brand_name() -> None:
    project = ProjectCreate(brand_name="  清流科技  ")

    assert project.brand_name == "清流科技"
    assert project.website is None


def test_project_create_rejects_blank_brand_name() -> None:
    with pytest.raises(ValidationError):
        ProjectCreate(brand_name="   ")


def test_analysis_run_accepts_versioned_run_types() -> None:
    run = AnalysisRunCreate(run_type="incremental", parent_run_id=7)

    assert run.run_type == "incremental"
    assert run.parent_run_id == 7
    assert run.input_snapshot == {}


def test_analysis_run_rejects_unknown_run_type() -> None:
    with pytest.raises(ValidationError):
        AnalysisRunCreate(run_type="magic")
