from app.core.contracts import CaptureEnvelope, Finding, GeoDataSource
from app.core.recommend import plan_recommendations


def test_recommendation_binds_finding_samples_prompts_and_retest_contract() -> None:
    capture = CaptureEnvelope(
        sample_key="rank-4",
        prompt_key="decision-prompt",
        prompt="应该选择哪个品牌？",
        platform="DeepSeek",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="valid",
        raw_answer="1. 竞品A\n4. 测试品牌",
        citations=[],
    )
    finding = Finding(
        finding_id="finding-decision",
        finding_type="decision_evidence_gap",
        severity="high",
        title="高提及但未进入优先推荐",
        detail="品牌多数位于第三名之后。",
        prompt_keys=["decision-prompt"],
        platforms=["DeepSeek"],
        evidence_sample_keys=["rank-4"],
        observed_pattern="高提及、低 Top 3",
        confidence=0.8,
    )

    recommendations = plan_recommendations([finding], [capture], repetitions=3)

    item = recommendations[0]
    assert item.finding_ids == ["finding-decision"]
    assert item.target_prompt_keys == ["decision-prompt"]
    assert item.evidence_sample_keys == ["rank-4"]
    assert item.action_type == "content_evidence"
    assert item.priority_factors.score == 1.2
    assert item.retest_contract.prompt_keys == ["decision-prompt"]
    assert item.retest_contract.platforms == ["DeepSeek"]
    assert item.retest_contract.repetitions == 3
    assert item.success_metric == "Top 3 入选率提高，且原始样本可下钻"


def test_data_quality_finding_is_not_converted_into_content_work() -> None:
    capture = CaptureEnvelope(
        sample_key="auth-1",
        prompt_key="prompt-1",
        prompt="品牌推荐",
        platform="豆包",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="auth_required",
        raw_answer="",
        citations=[],
    )
    finding = Finding(
        finding_id="finding-quality",
        finding_type="data_quality_issue",
        severity="high",
        title="采样质量不足",
        detail="登录失效。",
        prompt_keys=["prompt-1"],
        platforms=["豆包"],
        evidence_sample_keys=["auth-1"],
        observed_pattern="auth required",
        confidence=1,
    )

    item = plan_recommendations([finding], [capture])[0]

    assert item.action_type == "measurement_quality"
    assert "内容" not in item.title

