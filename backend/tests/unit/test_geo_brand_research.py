from app.services.geo_brand_research import compute_research_gate


def test_research_gate_blocks_ai_when_research_is_incomplete() -> None:
    gate = compute_research_gate(
        reachable_sources=6,
        source_tiers={"official", "community"},
        approved_facts=8,
        confirmed_demand_signals=3,
        confirmed_competitors=2,
        candidate_prompts=24,
        sourced_prompts=24,
        prompt_set_status="candidate",
    )

    assert gate["research_complete"] is False
    assert gate["ai_sampling_allowed"] is False
    assert gate["blockers"]


def test_research_gate_requires_human_publication_before_ai_sampling() -> None:
    gate = compute_research_gate(
        reachable_sources=12,
        source_tiers={"official", "authoritative", "media", "community"},
        approved_facts=18,
        confirmed_demand_signals=8,
        confirmed_competitors=5,
        candidate_prompts=24,
        sourced_prompts=24,
        prompt_set_status="candidate",
    )

    assert gate["research_complete"] is True
    assert gate["ai_sampling_allowed"] is False
    assert gate["blockers"] == ["Prompt Set 尚未人工发布"]


def test_research_gate_allows_ai_only_after_all_gates_pass() -> None:
    gate = compute_research_gate(
        reachable_sources=12,
        source_tiers={"official", "authoritative", "media", "community"},
        approved_facts=18,
        confirmed_demand_signals=8,
        confirmed_competitors=5,
        candidate_prompts=24,
        sourced_prompts=24,
        prompt_set_status="published",
    )

    assert gate["research_complete"] is True
    assert gate["ai_sampling_allowed"] is True
    assert gate["blockers"] == []
