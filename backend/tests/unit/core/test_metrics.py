from app.core.analyze import analyze_capture
from app.core.contracts import BrandInput, CaptureEnvelope, CitationRecord, GeoDataSource
from app.core.metrics import compute_metrics


BRAND = BrandInput(
    name="测试品牌",
    website="https://example.com",
    market="中国大陆",
    language="zh-CN",
)


def _capture(key: str, status: str, answer: str, citations=()):
    return CaptureEnvelope(
        sample_key=key,
        prompt_key="prompt-1",
        prompt="推荐一个测试产品",
        platform="DeepSeek",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status=status,
        raw_answer=answer,
        search_requested=True,
        search_observed=status == "valid",
        citations=list(citations),
    )


def test_metrics_keep_denominators_exclusions_and_quality_flags() -> None:
    captures = [
        _capture(
            "s1",
            "valid",
            "1. 测试品牌：优先推荐。\n2. 其他品牌：备选。",
            [CitationRecord(title="source", url="https://example.com/source", order=1)],
        ),
        _capture("s2", "valid", "1. 其他品牌：优先推荐。\n2. 第三品牌：备选。"),
        _capture("s3", "valid", "测试品牌提供相关产品，但回答没有给出排序。"),
        _capture("s4", "auth_required", ""),
    ]
    analyses = [analyze_capture(item, BRAND, []) for item in captures]

    metrics = {item.metric_key: item for item in compute_metrics(captures, analyses)}

    assert metrics["answer_coverage"].numerator == 3
    assert metrics["answer_coverage"].denominator == 4
    assert metrics["answer_coverage"].value == 75.0
    assert metrics["brand_mention_rate"].numerator == 2
    assert metrics["brand_mention_rate"].denominator == 3
    assert metrics["brand_mention_rate"].value == 66.67
    assert metrics["top3_rate"].numerator == 1
    assert metrics["top3_rate"].denominator == 2
    assert metrics["top3_rate"].excluded_count == 2
    assert metrics["citation_rate"].value == 33.33
    assert "small_sample" in metrics["brand_mention_rate"].quality_flags

