from app.core.analyze import analyze_capture
from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CitationRecord,
    CompetitorCandidate,
    GeoDataSource,
)


def _brand() -> BrandInput:
    return BrandInput(
        name="蔚来",
        aliases=["NIO"],
        website="https://www.nio.cn/",
        market="中国大陆",
        language="zh-CN",
    )


def _competitors() -> list[CompetitorCandidate]:
    return [
        CompetitorCandidate(
            name="问界",
            aliases=["AITO"],
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        ),
        CompetitorCandidate(
            name="理想汽车",
            aliases=["理想"],
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        ),
    ]


def test_ranked_answer_extracts_brand_and_competitor_positions() -> None:
    capture = CaptureEnvelope(
        sample_key="nio-ranked-1",
        prompt_key="nev-recommend",
        prompt="新能源汽车品牌推荐",
        platform="DeepSeek",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="valid",
        raw_answer="1. 问界：适合重视增程补能的用户。\n2. 蔚来：适合重视纯电和换电服务的用户。\n3. 理想汽车：适合家庭用户。",
        search_requested=True,
        search_observed=True,
        citations=[],
    )

    result = analyze_capture(capture, _brand(), _competitors())

    assert result.eligible is True
    assert result.brand_mentioned is True
    assert result.brand_rank == 2
    assert result.brand_mention_order_rank == 2
    assert result.mention_order_top3 is True
    assert result.has_ranked_list is True
    assert result.top1 is False
    assert result.top3 is True
    assert result.top5 is True
    assert result.recommended is True
    assert result.competitor_ranks == {"问界": 1, "理想汽车": 3}


def test_unstructured_answer_keeps_first_mention_order_separate_from_explicit_rank() -> None:
    capture = CaptureEnvelope(
        sample_key="nio-order-1",
        prompt_key="brand-check",
        prompt="品牌推荐",
        platform="DeepSeek",
        data_source=GeoDataSource.REFERENCE_IMPORT,
        repetition=1,
        status="valid",
        raw_answer="问界适合增程用户。理想汽车适合家庭。蔚来适合重视换电的用户。",
        citations=[],
    )

    result = analyze_capture(capture, _brand(), _competitors())

    assert result.brand_rank is None
    assert result.has_ranked_list is False
    assert result.brand_mention_order_rank == 3
    assert result.mention_order_top3 is True
    assert result.competitor_mention_order_ranks == {"问界": 1, "理想汽车": 2}


def test_latin_alias_uses_word_boundaries() -> None:
    capture = CaptureEnvelope(
        sample_key="nio-boundary-1",
        prompt_key="brand-check",
        prompt="品牌验证",
        platform="ChatGPT Search",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="valid",
        raw_answer="UNIONized services are discussed, but the target brand is absent.",
        citations=[],
    )

    result = analyze_capture(capture, _brand(), [])

    assert result.brand_mentioned is False
    assert result.brand_mentions == 0


def test_failed_capture_is_excluded_instead_of_counted_as_brand_miss() -> None:
    capture = CaptureEnvelope(
        sample_key="nio-auth-1",
        prompt_key="brand-check",
        prompt="品牌验证",
        platform="豆包",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="auth_required",
        raw_answer="",
        citations=[],
    )

    result = analyze_capture(capture, _brand(), _competitors())

    assert result.eligible is False
    assert result.brand_mentioned is None
    assert result.quality_flags == ["auth_required"]


def test_citations_are_canonicalized_and_deduplicated() -> None:
    capture = CaptureEnvelope(
        sample_key="nio-citations-1",
        prompt_key="brand-check",
        prompt="品牌验证",
        platform="Gemini",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=1,
        status="valid",
        raw_answer="蔚来提供换电服务。",
        search_requested=True,
        search_observed=True,
        citations=[
            CitationRecord(title="NIO", url="https://www.nio.cn/power/#swap", order=1),
            CitationRecord(title="NIO duplicate", url="https://WWW.NIO.CN/power/", order=2),
        ],
    )

    result = analyze_capture(capture, _brand(), _competitors())

    assert result.citation_count == 1
    assert result.citation_domains == ["www.nio.cn"]
