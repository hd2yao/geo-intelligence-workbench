from dataclasses import dataclass


@dataclass(frozen=True)
class IncrementalImpact:
    affected_stages: tuple[str, ...]
    reasons: tuple[str, ...]


_STAGE_ORDER = (
    "public_research",
    "research_synthesis",
    "prompt_planning",
    "ai_sampling",
    "diagnosis",
    "opportunity_planning",
    "report_review",
)

_INVALIDATION = {
    "region": "public_research",
    "language": "public_research",
    "source_scope": "public_research",
    "competitors": "research_synthesis",
    "target_users": "research_synthesis",
    "prompts": "prompt_planning",
    "platforms": "ai_sampling",
    "repetitions": "ai_sampling",
}


def analyze_incremental_impact(before: dict, after: dict) -> IncrementalImpact:
    changed = [key for key in _INVALIDATION if before.get(key) != after.get(key)]
    if not changed:
        return IncrementalImpact(affected_stages=(), reasons=())
    first_stage = min((_INVALIDATION[key] for key in changed), key=_STAGE_ORDER.index)
    start = _STAGE_ORDER.index(first_stage)
    reasons = tuple(f"{key} 发生变化，需从 {_INVALIDATION[key]} 重新计算" for key in changed)
    return IncrementalImpact(affected_stages=_STAGE_ORDER[start:], reasons=reasons)
