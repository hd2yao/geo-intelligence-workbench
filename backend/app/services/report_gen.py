from jinja2 import Template
from datetime import datetime


REPORT_TEMPLATE = """# GEO 检测报告

**品牌**：{{ brand_name }}
**检测时间**：{{ detected_at }}
**AI 平台**：{{ platform_name }}
**问题数量**：{{ total_questions }}
**综合评分**：{{ overall_score }}（{{ grade }}）

---

## 总览

| 指标 | 数值 |
|------|------|
| 品牌命中率 | {{ brand_hit_rate }}%（{{ brand_hit_count }}/{{ total_questions }}） |
| 推荐率 | {{ recommendation_rate }}% |
| 正面率 | {{ positive_rate }}% |
| 平均位置 | {{ avg_position }} |
| 竞品压力 | {{ competitor_pressure }} |

## 评分明细

{% if score_breakdown %}
- 品牌命中分：{{ score_breakdown.brand }}/40 {% if score_breakdown.brand >= 30 %}✅{% elif score_breakdown.brand > 0 %}⚠️{% else %}❌{% endif %}
- 位置分：{{ score_breakdown.position }}/20 {% if score_breakdown.position >= 15 %}✅{% elif score_breakdown.position > 0 %}⚠️{% else %}❌{% endif %}
- 情绪分：{{ score_breakdown.sentiment }}/15 {% if score_breakdown.sentiment >= 10 %}✅{% elif score_breakdown.sentiment > 0 %}⚠️{% else %}❌{% endif %}
- 竞品压力分：{{ score_breakdown.competitor }}/15 {% if score_breakdown.competitor >= 10 %}✅{% elif score_breakdown.competitor > 5 %}⚠️{% else %}❌{% endif %}
- 覆盖稳定性分：{{ score_breakdown.stability }}/10 {% if score_breakdown.stability >= 6 %}✅{% else %}⚠️{% endif %}
{% endif %}

## 问题明细

### ✅ 命中问题（{{ hit_count }} 个）

{% for item in hit_items %}
#### Q{{ loop.index }}: "{{ item.question }}"
- 品牌是否出现：✅ 是
- 出现次数：{{ item.brand_mentions }} 次
- 位置：{{ item.brand_position }}
- 情绪：{{ item.sentiment }}
- 推荐强度：{{ item.recommendation_strength }}
- 摘要：{{ item.answer_summary }}

{% endfor %}

### ❌ 未命中问题（{{ miss_count }} 个）

{% for item in miss_items %}
#### Q{{ loop.index }}: "{{ item.question }}"
- 品牌是否出现：❌ 否
- 原因：{{ item.reason or "品牌未出现在 AI 回答中" }}
- 建议：{{ item.improvement_suggestion }}

{% endfor %}

## 优化建议

{% for rec in recommendations %}
{{ loop.index }}. **{{ rec.priority }}优先级**{{ rec.content }}
{% endfor %}

## 原始回答

<details>
<summary>点击展开 {{ total_questions }} 个问题的原始 AI 回答</summary>

{% for item in all_items %}
### Q{{ loop.index }}: "{{ item.question }}"
**平台**：{{ item.platform }}
**品牌命中**：{% if item.brand_mentioned %}✅{% else %}❌{% endif %}

{{ item.raw_answer }}

---
{% endfor %}
</details>

---

*本报告由 GEO MVP 系统自动生成 | 检测时间：{{ detected_at }}*
"""


def generate_markdown_report(
    brand_name: str,
    detected_at: str,
    platform_name: str,
    total_questions: int,
    overall_score: float,
    grade: str,
    brand_hit_rate: float,
    brand_hit_count: int,
    recommendation_rate: float,
    positive_rate: float,
    avg_position: str,
    competitor_pressure: str,
    score_breakdown: dict | None,
    hit_items: list[dict],
    miss_items: list[dict],
    recommendations: list[dict],
    all_items: list[dict],
) -> str:
    """生成 Markdown 格式报告"""
    template = Template(REPORT_TEMPLATE)
    return template.render(
        brand_name=brand_name,
        detected_at=detected_at,
        platform_name=platform_name,
        total_questions=total_questions,
        overall_score=overall_score,
        grade=grade,
        brand_hit_rate=round(brand_hit_rate * 100, 1) if brand_hit_rate else 0,
        brand_hit_count=brand_hit_count,
        recommendation_rate=round(recommendation_rate * 100, 1) if recommendation_rate else 0,
        positive_rate=round(positive_rate * 100, 1) if positive_rate else 0,
        avg_position=avg_position or "未出现",
        competitor_pressure=competitor_pressure or "无",
        score_breakdown=score_breakdown,
        hit_count=len(hit_items),
        miss_count=len(miss_items),
        hit_items=hit_items,
        miss_items=miss_items,
        recommendations=recommendations,
        all_items=all_items,
    )
