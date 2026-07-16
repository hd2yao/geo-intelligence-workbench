from app.core.contracts import DemandSignal
from app.core.demand import assess_prompt_demand


def test_two_independent_confirmed_signal_types_validate_prompt_demand() -> None:
    signals = [
        DemandSignal(
            signal_id="signal-search",
            prompt_key="prompt-1",
            source_type="search_result",
            source_ref="https://example.com/search",
            observed_text="有用户持续搜索该问题",
            status="confirmed",
            strength=3,
        ),
        DemandSignal(
            signal_id="signal-support",
            prompt_key="prompt-1",
            source_type="customer_support",
            source_ref="ticket-set-2026-07",
            observed_text="客服工单重复出现该问题",
            status="confirmed",
            strength=4,
        ),
    ]

    assessment = assess_prompt_demand("prompt-1", signals)

    assert assessment.status == "validated"
    assert assessment.confirmed_signal_count == 2
    assert assessment.source_type_count == 2
    assert assessment.can_create_content_opportunity is True


def test_single_or_candidate_signal_does_not_manufacture_demand() -> None:
    signals = [
        DemandSignal(
            signal_id="signal-one",
            prompt_key="prompt-1",
            source_type="search_suggestion",
            source_ref="suggestion:1",
            observed_text="单一搜索建议",
            status="confirmed",
            strength=2,
        ),
        DemandSignal(
            signal_id="signal-ai",
            prompt_key="prompt-1",
            source_type="ai_observed",
            source_ref="sample-1",
            observed_text="AI 回答提到了问题，但尚未证明用户需求",
            status="candidate",
            strength=3,
        ),
    ]

    assessment = assess_prompt_demand("prompt-1", signals)

    assert assessment.status == "insufficient_evidence"
    assert assessment.can_create_content_opportunity is False
    assert assessment.confirmed_signal_ids == ["signal-one"]


def test_no_signal_is_explicitly_classified_instead_of_assumed_as_whitespace() -> None:
    assessment = assess_prompt_demand("prompt-missing", [])

    assert assessment.status == "no_evidence"
    assert assessment.confidence == 0
    assert assessment.can_create_content_opportunity is False
