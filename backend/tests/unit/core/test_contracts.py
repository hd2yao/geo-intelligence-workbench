import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    FactCandidate,
    GeoDataSource,
    SourceRecord,
)


FIXTURE_ROOT = Path(__file__).parents[2] / "fixtures" / "geo_core"


def test_brand_input_rejects_browser_secrets() -> None:
    with pytest.raises(ValidationError):
        BrandInput.model_validate(
            {
                "name": "测试品牌",
                "website": "https://example.com",
                "market": "中国大陆",
                "language": "zh-CN",
                "cookie": "must-not-enter-contract",
            }
        )


def test_approved_fact_requires_at_least_one_source() -> None:
    with pytest.raises(ValidationError, match="批准事实必须绑定来源"):
        FactCandidate(
            subject="测试品牌",
            predicate="适用用户",
            value="成长型团队",
            status="approved",
            source_ids=[],
        )


def test_capture_failure_is_not_forced_to_contain_an_answer() -> None:
    capture = CaptureEnvelope(
        sample_key="sample-auth-1",
        prompt_key="prompt-1",
        prompt="有哪些适合成长型团队的工具？",
        platform="DeepSeek",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="auth_required",
        raw_answer="",
        search_requested=True,
        search_observed=False,
        citations=[],
    )

    assert capture.status == "auth_required"
    assert capture.raw_answer == ""


def test_valid_capture_requires_a_non_empty_answer() -> None:
    with pytest.raises(ValidationError, match="有效样本必须包含回答"):
        CaptureEnvelope(
            sample_key="sample-valid-1",
            prompt_key="prompt-1",
            prompt="有哪些适合成长型团队的工具？",
            platform="DeepSeek",
            data_source=GeoDataSource.BROWSER_NATIVE,
            repetition=1,
            status="valid",
            raw_answer="  ",
            search_requested=True,
            search_observed=True,
            citations=[],
        )


def test_golden_fixtures_are_valid_brand_inputs() -> None:
    for name in ("unseen_brand.json", "nio_reference.json"):
        payload = json.loads((FIXTURE_ROOT / name).read_text(encoding="utf-8"))
        brand = BrandInput.model_validate(payload["brand"])
        sources = [SourceRecord.model_validate(item) for item in payload["sources"]]

        assert brand.name
        assert all(source.source_id for source in sources)

