import pytest

from app.services.workbench.state_machine import InvalidStageTransition, transition_stage


def test_running_stage_can_wait_for_user_with_reason() -> None:
    result = transition_stage("running", "waiting_for_user", reason="challenge_required")

    assert result.status == "waiting_for_user"
    assert result.reason == "challenge_required"


def test_completed_stage_cannot_be_reopened() -> None:
    with pytest.raises(InvalidStageTransition):
        transition_stage("completed", "running")


def test_waiting_stage_can_resume() -> None:
    result = transition_stage("waiting_for_user", "running")

    assert result.status == "running"
