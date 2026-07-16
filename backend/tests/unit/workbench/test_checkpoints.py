from app.services.workbench.checkpoints import checkpoint_for_stage


def test_platform_challenge_creates_actionable_checkpoint() -> None:
    checkpoint = checkpoint_for_stage(
        stage_key="ai_sampling",
        reason="challenge_required",
        request_id="req-123",
    )

    assert checkpoint.action == "resolve_platform_challenge"
    assert checkpoint.request_id == "req-123"
    assert checkpoint.can_auto_resume is False
