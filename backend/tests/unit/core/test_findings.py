from app.core.analyze import analyze_capture
from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    GeoDataSource,
)
from app.core.findings import generate_findings
from app.core.metrics import compute_metrics


BRAND = BrandInput(
    name="测试品牌",
    website="https://example.com",
    market="中国大陆",
    language="zh-CN",
)


def _valid_capture(index: int, brand_rank: int) -> CaptureEnvelope:
    lines = [f"{rank}. {'测试品牌' if rank == brand_rank else f'竞品{rank}'}：候选方案。" for rank in range(1, 7)]
    return CaptureEnvelope(
        sample_key=f"rank-{index}",
        prompt_key="decision-prompt",
        prompt="应该选择哪个品牌？",
        platform="DeepSeek",
        data_source=GeoDataSource.BROWSER_NATIVE,
        repetition=index,
        status="valid",
        raw_answer="\n".join(lines),
        search_requested=True,
        search_observed=True,
        citations=[],
    )


def test_high_mentions_but_low_top3_becomes_decision_evidence_gap() -> None:
    captures = [_valid_capture(index, rank) for index, rank in enumerate((4, 5, 1, 4), start=1)]
    analyses = [analyze_capture(item, BRAND, []) for item in captures]
    metrics = compute_metrics(captures, analyses)

    findings = generate_findings(captures, analyses, metrics)

    gap = next(item for item in findings if item.finding_type == "decision_evidence_gap")
    assert gap.confidence == 1.0
    assert set(gap.evidence_sample_keys) == {"rank-1", "rank-2", "rank-4"}


def test_capture_failures_create_quality_finding_not_visibility_miss() -> None:
    captures = [
        CaptureEnvelope(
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
    ]
    analyses = [analyze_capture(item, BRAND, []) for item in captures]
    metrics = compute_metrics(captures, analyses)

    findings = generate_findings(captures, analyses, metrics)

    assert [item.finding_type for item in findings] == ["data_quality_issue"]


def test_missing_demand_evidence_does_not_become_content_opportunity() -> None:
    captures = [
        CaptureEnvelope(
            sample_key="no-demand-1",
            prompt_key="invented-category",
            prompt="不存在的新品类有哪些推荐？",
            platform="Gemini",
            data_source=GeoDataSource.BROWSER_NATIVE,
            repetition=1,
            status="valid",
            raw_answer="目前没有足够公开信息支持该品类。",
            citations=[],
        )
    ]
    analyses = [analyze_capture(item, BRAND, []) for item in captures]
    metrics = compute_metrics(captures, analyses)

    findings = generate_findings(
        captures,
        analyses,
        metrics,
        demand_validated=False,
    )

    types = {item.finding_type for item in findings}
    assert "demand_not_validated" in types
    assert "category_whitespace" not in types


def test_prompt_level_visibility_gap_is_found_when_overall_rate_hides_it() -> None:
    captures = []
    for index in range(1, 7):
        prompt_key = "generic-category" if index <= 2 else "specific-scenario"
        answer = "推荐竞品甲和竞品乙。" if index <= 2 else "测试品牌适合这个具体场景。"
        captures.append(
            CaptureEnvelope(
                sample_key=f"intent-{index}",
                prompt_key=prompt_key,
                prompt="品牌推荐",
                platform="DeepSeek" if index % 2 else "千问",
                data_source=GeoDataSource.BROWSER_NATIVE,
                repetition=index,
                status="valid",
                raw_answer=answer,
                citations=[],
            )
        )
    competitor = CompetitorCandidate(
        name="竞品甲",
        origin="seeded",
        relationship="direct",
        review_status="confirmed",
    )
    analyses = [analyze_capture(item, BRAND, [competitor]) for item in captures]
    metrics = compute_metrics(captures, analyses)

    findings = generate_findings(captures, analyses, metrics)

    gap = next(item for item in findings if item.finding_type == "visibility_gap")
    assert gap.prompt_keys == ["generic-category"]
    assert set(gap.evidence_sample_keys) == {"intent-1", "intent-2"}
