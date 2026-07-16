from __future__ import annotations

from app.core.contracts import DemandAssessment, DemandSignal


def assess_prompt_demand(
    prompt_key: str,
    signals: list[DemandSignal],
) -> DemandAssessment:
    confirmed = sorted(
        (
            item
            for item in signals
            if item.prompt_key == prompt_key and item.status == "confirmed"
        ),
        key=lambda item: item.signal_id,
    )
    source_types = {item.source_type for item in confirmed}
    if not confirmed:
        status = "no_evidence"
    elif len(source_types) >= 2:
        status = "validated"
    else:
        status = "insufficient_evidence"
    confidence = min(1.0, 0.25 * len(confirmed) + 0.25 * len(source_types))
    return DemandAssessment(
        prompt_key=prompt_key,
        status=status,
        confirmed_signal_count=len(confirmed),
        source_type_count=len(source_types),
        confirmed_signal_ids=[item.signal_id for item in confirmed],
        confidence=round(confidence, 2),
        can_create_content_opportunity=status == "validated",
    )
