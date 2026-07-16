from dataclasses import dataclass


@dataclass(frozen=True)
class Checkpoint:
    action: str
    request_id: str | None
    can_auto_resume: bool


def checkpoint_for_stage(*, stage_key: str, reason: str, request_id: str | None = None) -> Checkpoint:
    if stage_key == "ai_sampling" and reason == "challenge_required":
        return Checkpoint(
            action="resolve_platform_challenge",
            request_id=request_id,
            can_auto_resume=False,
        )
    return Checkpoint(action="review_stage", request_id=request_id, can_auto_resume=False)
