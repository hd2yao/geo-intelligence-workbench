from dataclasses import dataclass


class InvalidStageTransition(ValueError):
    pass


@dataclass(frozen=True)
class StageTransition:
    status: str
    reason: str | None = None


_ALLOWED = {
    "pending": {"running", "skipped"},
    "running": {"waiting_for_user", "blocked", "partial", "completed", "failed"},
    "waiting_for_user": {"running", "blocked", "failed"},
    "blocked": {"running", "failed"},
    "partial": set(),
    "completed": set(),
    "failed": {"running"},
    "skipped": set(),
}


def transition_stage(current: str, target: str, *, reason: str | None = None) -> StageTransition:
    if target not in _ALLOWED.get(current, set()):
        raise InvalidStageTransition(f"不允许阶段从 {current} 迁移到 {target}")
    if target in {"waiting_for_user", "blocked", "failed"} and not reason:
        raise InvalidStageTransition(f"迁移到 {target} 必须提供原因")
    return StageTransition(status=target, reason=reason)
