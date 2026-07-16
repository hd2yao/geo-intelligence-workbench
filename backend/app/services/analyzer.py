import json
import re
from dataclasses import dataclass


@dataclass
class RuleAnalysisResult:
    """规则分析结果（确定性，无需 LLM）"""
    brand_mentioned: bool
    brand_mentions: int  # 品牌出现次数
    brand_alias_hit: str | None  # 命中的别名
    brand_position: str  # first|middle|last|not_found
    brand_position_ratio: float  # 0-1，品牌文字位置相对于回答总长度的比例
    competitor_mentions: dict[str, int]  # {"竞品A": 2, "竞品B": 1}


def normalize_text(text: str) -> str:
    """规范化文本用于匹配"""
    return text.lower().strip()


def find_all_positions(text: str, keyword: str) -> list[int]:
    """找出关键词在文本中的所有出现位置"""
    text_lower = normalize_text(text)
    keyword_lower = normalize_text(keyword)
    positions = []
    start = 0
    while True:
        pos = text_lower.find(keyword_lower, start)
        if pos == -1:
            break
        positions.append(pos)
        start = pos + 1
    return positions


def analyze_rules(
    answer: str,
    brand_name: str,
    brand_aliases: list[str],
    competitors: list[dict],  # [{"name": "竞品A", "aliases": ["别名1"]}]
) -> RuleAnalysisResult:
    """
    纯规则分析，结果确定，无随机性。
    
    分析内容：
    1. 品牌是否出现 + 出现次数 + 首次位置
    2. 品牌出现位置（前1/3、中1/3、后1/3）
    3. 竞品出现列表 + 出现次数
    """
    if not answer or not answer.strip():
        return RuleAnalysisResult(
            brand_mentioned=False,
            brand_mentions=0,
            brand_alias_hit=None,
            brand_position="not_found",
            brand_position_ratio=1.0,
            competitor_mentions={},
        )

    answer_len = len(answer)
    
    # 1. 品牌命中检测
    # 品牌名称 + 所有别名都作为匹配目标
    all_brand_names = [brand_name] + brand_aliases
    all_brand_names = [n.strip() for n in all_brand_names if n.strip()]
    
    brand_mentioned = False
    brand_mentions = 0
    brand_alias_hit = None
    first_position = None
    
    for name in all_brand_names:
        if not name:
            continue
        positions = find_all_positions(answer, name)
        if positions:
            brand_mentioned = True
            brand_mentions += len(positions)
            if first_position is None:
                first_position = positions[0]
                brand_alias_hit = name
    
    # 2. 位置分析
    if first_position is not None and answer_len > 0:
        position_ratio = first_position / answer_len
        if position_ratio < 0.33:
            position = "first"
        elif position_ratio < 0.66:
            position = "middle"
        else:
            position = "last"
    else:
        position = "not_found"
        position_ratio = 1.0  # 完全未出现给最差位置
    
    # 3. 竞品命中检测
    competitor_mentions = {}
    for comp in competitors:
        comp_name = comp.get("name", "").strip()
        if not comp_name:
            continue
        count = normalize_text(answer).count(normalize_text(comp_name))
        if count > 0:
            competitor_mentions[comp_name] = count
        
        # 也检查别名
        for alias in comp.get("aliases", []):
            if not alias.strip():
                continue
            count_alias = normalize_text(answer).count(normalize_text(alias))
            if count_alias > 0:
                competitor_mentions[comp_name] = competitor_mentions.get(comp_name, 0) + count_alias
    
    return RuleAnalysisResult(
        brand_mentioned=brand_mentioned,
        brand_mentions=brand_mentions,
        brand_alias_hit=brand_alias_hit,
        brand_position=position,
        brand_position_ratio=position_ratio,
        competitor_mentions=competitor_mentions,
    )
