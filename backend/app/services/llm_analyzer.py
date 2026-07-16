import json
import re
from dataclasses import dataclass, asdict

from app.services.providers.base import AIResponse


ANALYSIS_PROMPT_TEMPLATE = """你是一个 GEO（生成式引擎优化）分析专家。请分析以下 AI 回答，判断其对目标品牌的描述质量。

目标品牌：{brand_name}
品牌别名：{brand_aliases}
品牌核心卖点：{selling_points}
竞品列表：{competitor_names}

用户问题：{question}

AI 回答：
{answer}

请以 JSON 格式输出分析结果，不要输出任何其他内容：
{{
    "sentiment": "positive|neutral|negative|not_found",
    "sentiment_score": -1.0 到 1.0 的浮点数,
    "is_recommended": true|false,
    "recommendation_strength": "strong|moderate|weak|none",
    "answer_summary": "50字以内的回答摘要",
    "improvement_suggestion": "具体可执行的优化建议，引用具体问题，150字以内",
    "missing_topics": "缺失的话题或信息",
    "reason": "判断原因的简要说明，100字以内"
}}

注意：
- sentiment_score: 1.0=非常正面, 0.0=中性, -1.0=非常负面
- 如果品牌未被提及，sentiment 填 "not_found"
- improvement_suggestion 必须具体，不能泛泛而谈，必须引用具体问题内容
- 只输出 JSON，不要有任何前缀或后缀文字
"""


@dataclass
class LLMAnalysisResult:
    """LLM 二次分析结果（有一定随机性）"""
    sentiment: str  # positive|neutral|negative|not_found
    sentiment_score: float  # -1.0 to 1.0
    is_recommended: bool
    recommendation_strength: str  # strong|moderate|weak|none
    answer_summary: str
    improvement_suggestion: str
    missing_topics: str
    reason: str


def parse_llm_json_response(content: str) -> dict:
    """解析 LLM 返回的 JSON，容错处理"""
    # 尝试提取 JSON 块
    content = content.strip()
    
    # 如果包含 markdown 代码块，去掉
    if content.startswith("```"):
        lines = content.split("\n")
        content = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
    
    # 去掉前后空白
    content = content.strip()
    
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        # 尝试提取 JSON 对象
        start = content.find("{")
        end = content.rfind("}") + 1
        if start != -1 and end > start:
            try:
                return json.loads(content[start:end])
            except json.JSONDecodeError:
                pass
        return {}


async def llm_analyze(
    provider,  # VolcEngineProvider 实例
    answer: str,
    question: str,
    brand_name: str,
    brand_aliases: list[str],
    selling_points: str,
    competitors: list[dict],
    model: str | None = None,  # 如果不传，从配置读取
) -> LLMAnalysisResult:
    """
    调用 DeepSeek 进行二次分析。
    temperature=0 固定为 0，减少分析随机性。
    """
    competitor_names = ", ".join([c.get("name", "") for c in competitors]) or "无"
    brand_aliases_str = ", ".join(brand_aliases) if brand_aliases else "无"
    
    if model is None:
        from app.config import settings as cfg
        model = cfg.deepseek_model
    
    prompt = ANALYSIS_PROMPT_TEMPLATE.format(
        brand_name=brand_name,
        brand_aliases=brand_aliases_str,
        selling_points=selling_points or "无",
        competitor_names=competitor_names,
        question=question,
        answer=answer,
    )
    
    response = await provider.ask(
        question=prompt,
        model=model,
        temperature=0.0,  # 固定为 0，减少分析随机性
        max_tokens=1024,
    )
    
    if response.error:
        # API 调用失败，返回默认结果
        return LLMAnalysisResult(
            sentiment="neutral",
            sentiment_score=0.0,
            is_recommended=False,
            recommendation_strength="none",
            answer_summary="（分析失败）",
            improvement_suggestion="（分析失败，无法生成建议）",
            missing_topics="",
            reason=f"LLM 分析调用失败：{response.error}",
        )
    
    parsed = parse_llm_json_response(response.answer)
    
    if not parsed:
        return LLMAnalysisResult(
            sentiment="neutral",
            sentiment_score=0.0,
            is_recommended=False,
            recommendation_strength="none",
            answer_summary="（分析结果解析失败）",
            improvement_suggestion="（分析结果解析失败）",
            missing_topics="",
            reason="无法解析 LLM 返回的 JSON",
        )
    
    return LLMAnalysisResult(
        sentiment=parsed.get("sentiment", "neutral"),
        sentiment_score=float(parsed.get("sentiment_score", 0.0)),
        is_recommended=bool(parsed.get("is_recommended", False)),
        recommendation_strength=parsed.get("recommendation_strength", "none"),
        answer_summary=parsed.get("answer_summary", "")[:100],
        improvement_suggestion=parsed.get("improvement_suggestion", "")[:200],
        missing_topics=parsed.get("missing_topics", ""),
        reason=parsed.get("reason", "")[:150],
    )
