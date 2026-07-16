import json
from dataclasses import dataclass

from app.services.analyzer import RuleAnalysisResult
from app.services.llm_analyzer import LLMAnalysisResult


@dataclass
class GEOScore:
    """GEO 评分结果"""
    overall_score: float  # 0-100
    brand_hit_score: float  # 0-40
    position_score: float  # 0-20
    sentiment_score: float  # 0-15
    competitor_score: float  # 0-15
    stability_score: float  # 0-10
    explanation: str  # 评分说明
    grade: str  # A+/A/B+/B/C


def _calc_brand_hit_score(
    rule: RuleAnalysisResult,
    llm: LLMAnalysisResult,
) -> tuple[float, str]:
    """计算品牌命中分（满分40）"""
    if not rule.brand_mentioned:
        return 0.0, "品牌未被提及（0/40）"
    
    # 正面推荐 = 40，中性提及 = 30，模糊提及 = 15
    if llm.is_recommended or llm.sentiment == "positive":
        score = 40.0
        reason = f"品牌被正面推荐（{rule.brand_mentions}次，{rule.brand_alias_hit}）"
    elif llm.sentiment == "neutral":
        score = 30.0
        reason = f"品牌被中性提及（{rule.brand_mentions}次）"
    elif llm.sentiment == "negative":
        score = 0.0
        reason = "品牌被负面描述（0/40）"
    else:
        score = 15.0
        reason = f"品牌被提及但语义不明确（{rule.brand_mentions}次）"
    
    return score, reason


def _calc_position_score(position: str, rule: RuleAnalysisResult) -> tuple[float, str]:
    """计算位置分（满分20）"""
    position_scores = {
        "first": 20.0,
        "middle": 12.0,
        "last": 6.0,
        "not_found": 0.0,
    }
    score = position_scores.get(position, 0.0)
    reasons = {
        "first": f"品牌出现在回答前1/3（位置比例{rule.brand_position_ratio:.0%}）",
        "middle": f"品牌出现在回答中1/3（位置比例{rule.brand_position_ratio:.0%}）",
        "last": f"品牌出现在回答后1/3（位置比例{rule.brand_position_ratio:.0%}）",
        "not_found": "品牌未出现在回答中",
    }
    return score, reasons.get(position, "")


def _calc_sentiment_score(llm: LLMAnalysisResult) -> tuple[float, str]:
    """计算情绪分（满分15）"""
    score_map = [
        (0.8, 15.0, "非常正面（0.8+）"),
        (0.3, 10.0, "中等正面（0.3-0.8）"),
        (-0.3, 5.0, "中性（-0.3到0.3）"),
        (-1.0, 0.0, "负面（< -0.3）"),
    ]
    
    for threshold, score, reason in score_map:
        if llm.sentiment_score >= threshold:
            return score, f"情绪{reason}，分数{llm.sentiment_score}（{score}/15）"
    
    return 0.0, f"情绪负面，{llm.sentiment_score}（0/15）"


def _calc_competitor_score(
    competitor_mentions: dict[str, int],
    brand_position: str,
) -> tuple[float, str]:
    """计算竞品压力分（满分15）"""
    total_competitors = len(competitor_mentions)
    total_mentions = sum(competitor_mentions.values())
    
    if total_competitors == 0:
        return 15.0, "无竞品出现（15/15）"
    
    if total_competitors >= 3:
        return 0.0, f"3+个竞品出现（{total_competitors}个），无得分（0/15）"
    
    if total_competitors == 2:
        return 6.0, f"2个竞品出现，共{total_mentions}次（6/15）"
    
    # 1个竞品
    if brand_position == "first":
        return 9.0, f"1个竞品出现，竞品在品牌后（9/15）"
    else:
        return 12.0, f"1个竞品出现，竞品在品牌前（12/15）"


def _calc_stability_score(hit_count: int, total_count: int) -> tuple[float, str]:
    """计算覆盖稳定性分（满分10）"""
    if total_count == 0:
        return 0.0, "无数据（0/10）"
    
    hit_rate = hit_count / total_count
    
    if hit_rate >= 1.0:
        return 10.0, f"100%命中（{hit_count}/{total_count}）"
    elif hit_rate >= 0.8:
        return 8.0, f"{hit_rate:.0%}命中（{hit_count}/{total_count}）"
    elif hit_rate >= 0.6:
        return 6.0, f"{hit_rate:.0%}命中（{hit_count}/{total_count}）"
    elif hit_rate >= 0.4:
        return 3.0, f"{hit_rate:.0%}命中（{hit_count}/{total_count}）"
    else:
        return 0.0, f"{hit_rate:.0%}命中（{hit_count}/{total_count}）"


def _score_to_grade(score: float) -> str:
    """分数转等级"""
    if score >= 90:
        return "A+"
    elif score >= 80:
        return "A"
    elif score >= 70:
        return "B+"
    elif score >= 60:
        return "B"
    else:
        return "C"


def calc_geo_score(
    rule: RuleAnalysisResult,
    llm: LLMAnalysisResult,
    total_brand_hits: int,
    total_questions: int,
) -> GEOScore:
    """
    计算单条检测结果的 GEO 评分。
    
    总分 = 品牌命中分(40) + 位置分(20) + 情绪分(15) + 竞品压力分(15) + 稳定性分(10)
    """
    brand_score, brand_reason = _calc_brand_hit_score(rule, llm)
    position_score, position_reason = _calc_position_score(rule.brand_position, rule)
    sentiment_score_val, sentiment_reason = _calc_sentiment_score(llm)
    competitor_score_val, competitor_reason = _calc_competitor_score(
        rule.competitor_mentions, rule.brand_position
    )
    stability_score_val, stability_reason = _calc_stability_score(
        total_brand_hits, total_questions
    )
    
    total = brand_score + position_score + sentiment_score_val + competitor_score_val + stability_score_val
    
    explanation_parts = [
        f"品牌命中分：{brand_reason}",
        f"位置分：{position_reason}",
        f"情绪分：{sentiment_reason}",
        f"竞品压力：{competitor_reason}",
        f"覆盖稳定性：{stability_reason}",
    ]
    
    return GEOScore(
        overall_score=round(total, 1),
        brand_hit_score=brand_score,
        position_score=position_score,
        sentiment_score=sentiment_score_val,
        competitor_score=competitor_score_val,
        stability_score=stability_score_val,
        explanation="\n".join(explanation_parts),
        grade=_score_to_grade(total),
    )


def aggregate_scores(results: list[GEOScore]) -> dict:
    """聚合多条结果的分数"""
    if not results:
        return {
            "avg_score": 0.0,
            "avg_brand_hit": 0.0,
            "avg_position": 0.0,
            "avg_sentiment": 0.0,
            "avg_competitor": 0.0,
            "avg_stability": 0.0,
            "grade_distribution": {},
        }
    
    n = len(results)
    avg = lambda key: round(sum(getattr(r, key) for r in results) / n, 2)
    
    grades = [r.grade for r in results]
    grade_counts = {}
    for g in grades:
        grade_counts[g] = grade_counts.get(g, 0) + 1
    
    return {
        "avg_score": avg("overall_score"),
        "avg_brand_hit": avg("brand_hit_score"),
        "avg_position": avg("position_score"),
        "avg_sentiment": avg("sentiment_score"),
        "avg_competitor": avg("competitor_score"),
        "avg_stability": avg("stability_score"),
        "grade_distribution": grade_counts,
    }
