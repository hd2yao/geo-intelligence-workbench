from app.core.contracts import CompetitorCandidate, FactCandidate, SourceRecord
from app.core.research import (
    confirmed_direct_competitors,
    detect_fact_conflicts,
    rank_competitor_candidates,
    unique_sources,
)


def test_sources_are_deduplicated_by_canonical_url() -> None:
    sources = [
        SourceRecord(
            source_id="source-a",
            source_type="own",
            url="https://example.com/product/#overview",
            title="产品页",
            status="reachable",
        ),
        SourceRecord(
            source_id="source-b",
            source_type="own",
            url="https://EXAMPLE.com/product/",
            title="产品页重复记录",
            status="reachable",
        ),
    ]

    result = unique_sources(sources)

    assert len(result) == 1
    assert result[0].source_id == "source-a"


def test_conflicting_fact_values_are_flagged_for_review() -> None:
    facts = [
        FactCandidate(
            subject="澄明净水",
            predicate="滤芯更换周期",
            value="12个月",
            source_ids=["source-a"],
            confidence=0.8,
        ),
        FactCandidate(
            subject="澄明净水",
            predicate="滤芯更换周期",
            value="18个月",
            source_ids=["source-b"],
            confidence=0.7,
        ),
    ]

    reviewed, gaps = detect_fact_conflicts(facts)

    assert {item.status for item in reviewed} == {"conflicted"}
    assert gaps[0].gap_type == "fact_conflict"
    assert gaps[0].fact_keys == ["澄明净水::滤芯更换周期"]


def test_observed_competitor_does_not_enter_formal_comparison_without_confirmation() -> None:
    candidates = [
        CompetitorCandidate(
            name="净水品牌A",
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        ),
        CompetitorCandidate(
            name="生活方式媒体",
            origin="observed",
            relationship="unknown",
            review_status="pending",
        ),
    ]

    result = confirmed_direct_competitors(candidates)

    assert [item.name for item in result] == ["净水品牌A"]


def test_competitor_rank_exposes_all_factors_instead_of_market_share_claim() -> None:
    candidate = CompetitorCandidate(
        name="净水品牌B",
        origin="discovered",
        ai_answer_overlap=0.8,
        search_overlap=0.6,
        semantic_similarity=0.9,
        market_overlap=0.7,
        source_diversity=0.5,
    )

    ranked = rank_competitor_candidates([candidate])

    assert ranked[0].candidate_score == 0.73
    assert ranked[0].score_is_market_share is False
