from __future__ import annotations

from app.core.contracts import CaptureEnvelope, MetricResult, SampleAnalysis


def _percentage_metric(
    key: str,
    *,
    numerator: int,
    denominator: int,
    planned: int,
) -> MetricResult:
    flags: list[str] = []
    if denominator == 0:
        flags.append("no_data")
        value = None
    else:
        value = round(numerator / denominator * 100, 2)
        if denominator < 20:
            flags.append("small_sample")
    return MetricResult(
        metric_key=key,
        numerator=numerator,
        denominator=denominator,
        value=value,
        sample_count=denominator,
        excluded_count=max(0, planned - denominator),
        quality_flags=flags,
    )


def compute_metrics(
    captures: list[CaptureEnvelope],
    analyses: list[SampleAnalysis],
) -> list[MetricResult]:
    if {item.sample_key for item in captures} != {item.sample_key for item in analyses}:
        raise ValueError("Capture 与 Analysis 的 sample_key 集合必须一致")

    planned = len(captures)
    eligible = [item for item in analyses if item.eligible]
    ranked = [item for item in eligible if item.has_ranked_list]
    return [
        _percentage_metric(
            "answer_coverage",
            numerator=len(eligible),
            denominator=planned,
            planned=planned,
        ),
        _percentage_metric(
            "search_observed_rate",
            numerator=sum(item.search_observed for item in eligible),
            denominator=len(eligible),
            planned=planned,
        ),
        _percentage_metric(
            "brand_mention_rate",
            numerator=sum(item.brand_mentioned is True for item in eligible),
            denominator=len(eligible),
            planned=planned,
        ),
        _percentage_metric(
            "recommendation_rate",
            numerator=sum(item.recommended is True for item in eligible),
            denominator=len(eligible),
            planned=planned,
        ),
        _percentage_metric(
            "top3_rate",
            numerator=sum(item.top3 is True for item in ranked),
            denominator=len(ranked),
            planned=planned,
        ),
        _percentage_metric(
            "top5_rate",
            numerator=sum(item.top5 is True for item in ranked),
            denominator=len(ranked),
            planned=planned,
        ),
        _percentage_metric(
            "citation_rate",
            numerator=sum(item.citation_count > 0 for item in eligible),
            denominator=len(eligible),
            planned=planned,
        ),
    ]
