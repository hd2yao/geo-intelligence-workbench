import pytest

from app.services.workbench.impact_analysis import analyze_incremental_impact


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ({"competitors": ["A"]}, {"competitors": ["A", "B"]}, {"research_synthesis", "prompt_planning", "ai_sampling", "diagnosis", "opportunity_planning", "report_review"}),
        ({"platforms": ["DeepSeek"]}, {"platforms": ["DeepSeek", "千问"]}, {"ai_sampling", "diagnosis", "opportunity_planning", "report_review"}),
        ({"region": "中国"}, {"region": "上海"}, {"public_research", "research_synthesis", "prompt_planning", "ai_sampling", "diagnosis", "opportunity_planning", "report_review"}),
    ],
)
def test_material_changes_invalidate_affected_stages(before: dict, after: dict, expected: set[str]) -> None:
    impact = analyze_incremental_impact(before, after)

    assert set(impact.affected_stages) == expected
    assert impact.reasons


def test_note_only_change_does_not_invalidate_analysis() -> None:
    impact = analyze_incremental_impact({"note": "旧"}, {"note": "新"})

    assert impact.affected_stages == ()
