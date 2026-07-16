from app.services.workbench.reconnaissance import build_exploration_prompts, select_exploration_platform


def test_reconnaissance_builds_three_to_five_exploration_prompts() -> None:
    prompts = build_exploration_prompts("清流净水", industry="家用净水")

    assert 3 <= len(prompts) <= 5
    assert all("清流净水" in item or "家用净水" in item for item in prompts)
    assert len(set(prompts)) == len(prompts)


def test_platform_selection_only_uses_ready_authorized_native_platform() -> None:
    choice = select_exploration_platform(
        [
            {"name": "DeepSeek", "status": "ready", "authorized": True, "preflight": "passed", "weight": 100},
            {"name": "豆包", "status": "ready", "authorized": False, "preflight": "passed", "weight": 110},
            {"name": "千问", "status": "ready", "authorized": True, "preflight": "challenge_required", "weight": 120},
        ]
    )

    assert choice is not None
    assert choice.name == "DeepSeek"
    assert "已授权" in choice.reason


def test_platform_selection_returns_none_when_no_platform_is_safe() -> None:
    assert select_exploration_platform(
        [{"name": "DeepSeek", "status": "reference_available", "authorized": False, "preflight": "unknown", "weight": 100}]
    ) is None
