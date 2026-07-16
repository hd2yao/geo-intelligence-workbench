from app.services.analyzer import analyze_rules


def test_empty_answer_is_not_a_brand_miss_with_competitor_data() -> None:
    result = analyze_rules(
        answer="",
        brand_name="示例品牌",
        brand_aliases=["示例"],
        competitors=[{"name": "竞品A", "aliases": []}],
    )

    assert result.brand_mentioned is False
    assert result.brand_mentions == 0
    assert result.brand_position == "not_found"
    assert result.competitor_mentions == {}


def test_brand_alias_and_competitor_alias_are_counted() -> None:
    result = analyze_rules(
        answer="示例品牌适合入门。对比产品A时，示例仍然更容易使用。",
        brand_name="示例品牌",
        brand_aliases=["示例"],
        competitors=[{"name": "竞品A", "aliases": ["产品A"]}],
    )

    assert result.brand_mentioned is True
    assert result.brand_mentions == 3
    assert result.brand_alias_hit == "示例品牌"
    assert result.brand_position == "first"
    assert result.competitor_mentions == {"竞品A": 1}

