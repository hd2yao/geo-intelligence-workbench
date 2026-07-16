from __future__ import annotations

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    GeoDataSource,
)
from app.services.geo_core_v1_adapter import PromptSpec, build_v1_projection
from app.services.geo_nio_domestic_case import parse_deepseek_citations


def _brand() -> BrandInput:
    return BrandInput(
        name="测试汽车",
        aliases=["TEST AUTO"],
        website="https://example.com",
        market="中国大陆",
        language="zh-CN",
        products=["智能电动汽车"],
        personas=["家庭用户"],
        goals=["品牌推荐可见性"],
    )


def _capture(
    platform: str,
    status: str,
    answer: str = "",
    *,
    search_observed: bool = False,
) -> CaptureEnvelope:
    return CaptureEnvelope(
        sample_key=f"sample-{platform}",
        prompt_key="nev-recommendation",
        prompt="新能源汽车推荐",
        platform=platform,
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status=status,
        raw_answer=answer,
        search_requested=True,
        search_observed=search_observed,
        region="中国大陆",
        language="zh-CN",
    )


def test_build_v1_projection_keeps_valid_and_challenge_samples_separate() -> None:
    captures = [
        _capture("DeepSeek", "valid", "1. 竞品甲\n2. 竞品乙", search_observed=True),
        _capture("千问", "valid", "推荐竞品甲和竞品乙。"),
        _capture("豆包", "challenge_required"),
    ]
    competitors = [
        CompetitorCandidate(
            name="竞品甲",
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        )
    ]

    projection = build_v1_projection(
        brand=_brand(),
        prompt_specs=[
            PromptSpec(
                key="nev-recommendation",
                text="新能源汽车推荐",
                intent="品类推荐",
                journey_stage="认知",
                rationale="观察无品牌提示下的自然入选。",
            )
        ],
        captures=captures,
        competitors=competitors,
        demand_validated=True,
        retest_repetitions=3,
    )

    contract = projection["measurement_contract"]
    assert contract["data_source"] == "browser_native"
    assert contract["metric_profile"] == "native_calibration"
    assert contract["planned_samples"] == 3
    assert contract["valid_samples"] == 2
    assert contract["failed_samples"] == 1
    assert contract["limitations"]
    assert projection["funnel"]["brand_mention"] == 0
    assert {item["name"] for item in projection["platform_metrics"]} == {
        "DeepSeek",
        "千问",
        "豆包",
    }
    doubao = next(
        item for item in projection["platform_metrics"] if item["name"] == "豆包"
    )
    assert doubao["valid"] == 0
    assert doubao["failed"] == 1
    failed_sample = next(item for item in projection["samples"] if item["platform"] == "豆包")
    assert failed_sample["status"] == "challenge_required"
    assert failed_sample["brand_mentioned"] is None
    assert any(item["type"] == "data_quality_issue" for item in projection["findings"])


def test_deepseek_recovery_only_reads_links_inside_answer_container() -> None:
    citations = parse_deepseek_citations(
        """
        <aside><a href="https://private.example/history">历史记录</a></aside>
        <div class="ds-markdown">
          <p>回答<a href="https://source.example/article">-1</a></p>
          <a href="https://source.example/article">重复</a>
        </div>
        """
    )

    assert [item.url for item in citations] == ["https://source.example/article"]
    assert citations[0].title == "source.example"
