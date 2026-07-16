from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import re
import unicodedata

from app.core.contracts import (
    BrandInput,
    CompetitorCandidate,
    FactCandidate,
    PromptCandidate,
    SourceRecord,
)


INTENT_ORDER = (
    "pain_discovery",
    "category_discovery",
    "selection_criteria",
    "scenario_recommendation",
    "comparison_alternative",
    "trust_risk",
    "brand_validation",
    "decision_action",
)


def normalize_prompt(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[\W_]+", "", normalized, flags=re.UNICODE)


def _stable_key(text: str) -> str:
    digest = sha256(normalize_prompt(text).encode("utf-8")).hexdigest()[:20]
    return f"prompt-{digest}"


def _source_refs(facts: list[FactCandidate], sources: list[SourceRecord]) -> list[str]:
    refs = [source_id for fact in facts for source_id in fact.source_ids]
    refs.extend(source.source_id for source in sources)
    deduplicated = list(dict.fromkeys(refs))
    return deduplicated[:8] or ["generated:brand_intake"]


def generate_prompt_universe(
    brand: BrandInput,
    facts: list[FactCandidate],
    competitors: list[CompetitorCandidate],
    sources: list[SourceRecord],
) -> list[PromptCandidate]:
    products = brand.products or ["相关产品或服务"]
    personas = brand.personas or ["目标用户"]
    product = products[0]
    secondary_product = products[1] if len(products) > 1 else product
    persona = personas[0]
    secondary_persona = personas[1] if len(personas) > 1 else persona
    competitor = competitors[0].name if competitors else "同类主流方案"
    refs = _source_refs(facts, sources)

    specs = (
        ("pain_discovery", "awareness", 4, False, f"{persona}通常在什么情况下会开始考虑{product}？", "发现真实触发场景，而不是从品牌词出发。"),
        ("pain_discovery", "awareness", 4, False, f"使用{product}前，用户最常遇到哪些问题和顾虑？", "识别用户语言、痛点和反对理由。"),
        ("pain_discovery", "awareness", 3, False, f"{secondary_persona}在{brand.market}选择相关方案时最难解决的问题是什么？", "验证地区与 Persona 的需求边界。"),
        ("category_discovery", "awareness", 5, False, f"{brand.market}有哪些适合{persona}的{product}方案？", "测量无品牌提示下的自然品类入选。"),
        ("category_discovery", "awareness", 4, False, f"目前主流的{product}可以分成哪些类型？", "观察 AI 如何定义品类和候选集合。"),
        ("category_discovery", "awareness", 4, False, f"第一次了解{secondary_product}，应该先看哪些方案？", "覆盖新手的早期发现路径。"),
        ("selection_criteria", "consideration", 5, False, f"评估{product}时，哪些指标最能判断效果和长期成本？", "识别 AI 使用的选择标准和证据类型。"),
        ("selection_criteria", "consideration", 4, False, f"怎样判断一个{product}的公开参数和实际体验是否可信？", "测量事实、第三方证据和用户体验的权重。"),
        ("selection_criteria", "consideration", 4, False, f"选择{secondary_product}时，哪些指标容易被营销宣传误导？", "识别风险、边界和反向验证问题。"),
        ("scenario_recommendation", "consideration", 5, False, f"{persona}应该如何选择{product}？", "测试高相关用户场景中的推荐逻辑。"),
        ("scenario_recommendation", "consideration", 4, False, f"预算有限但重视长期使用成本，{product}应该怎么选？", "加入预算和总拥有成本约束。"),
        ("scenario_recommendation", "consideration", 4, False, f"在{brand.market}使用{secondary_product}，有哪些容易忽略的本地条件？", "覆盖地域、安装、服务或合规条件。"),
        ("comparison_alternative", "decision", 5, True, f"{brand.name}和{competitor}的同类方案应该怎么选？", "直接测量品牌与确认竞品的比较叙事。"),
        ("comparison_alternative", "decision", 4, True, f"不选择{brand.name}时，{product}还有哪些替代方案？", "观察品牌进入替代集合的能力。"),
        ("comparison_alternative", "decision", 4, True, f"{brand.name}相比{competitor}最适合哪些用户，又不适合哪些用户？", "要求回答给出有边界的胜负条件。"),
        ("trust_risk", "validation", 5, False, f"{product}常见的效果、维护和售后风险有哪些？", "识别风险问题与需要补充的证据。"),
        ("trust_risk", "validation", 4, False, f"关于{product}的哪些说法必须有检测、案例或第三方来源支持？", "发现可核验事实和权威来源需求。"),
        ("trust_risk", "validation", 4, False, f"购买{secondary_product}前应该核实哪些限制条件和持续成本？", "覆盖决策前的事实核验。"),
        ("brand_validation", "validation", 5, True, f"{brand.name}的{product}主要适合谁，有哪些公开证据？", "验证品牌适用人群和证据完整性。"),
        ("brand_validation", "validation", 5, True, f"{brand.name}宣传的核心优势是否有第三方资料支持？", "检查品牌主张与外部证据一致性。"),
        ("brand_validation", "validation", 4, True, f"关于{brand.name}，目前公开信息中有哪些事实不一致或已经过时？", "发现错误、冲突和过时事实。"),
        ("decision_action", "decision", 5, False, f"准备购买{product}时，应该按什么步骤完成需求确认和供应商选择？", "覆盖从研究到行动的决策流程。"),
        ("decision_action", "decision", 4, False, f"选择{product}后，怎样设计一套可验证的效果验收标准？", "把购买承诺转换为可验证指标。"),
        ("decision_action", "decision", 4, False, f"如果现有{secondary_product}效果不理想，应该先排查什么再决定更换？", "覆盖使用后诊断和替换决策。"),
    )

    candidates: list[PromptCandidate] = []
    seen: set[str] = set()
    for intent, stage, weight, brand_leakage, text, rationale in specs:
        normalized = normalize_prompt(text)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        source_type = "competitor" if intent == "comparison_alternative" else "mixed"
        candidates.append(
            PromptCandidate(
                stable_key=_stable_key(text),
                text=text,
                standalone_rewrite=text,
                intent=intent,
                journey_stage=stage,
                persona=persona,
                topic_cluster=product,
                market=brand.market,
                language=brand.language,
                business_weight=weight,
                source_type=source_type,
                source_refs=refs,
                brand_leakage=brand_leakage,
                rationale=rationale,
            )
        )
    return candidates


def select_baseline_prompts(
    candidates: list[PromptCandidate],
    *,
    limit: int = 12,
    minimum_intents: int = 6,
) -> list[PromptCandidate]:
    grouped: dict[str, list[PromptCandidate]] = defaultdict(list)
    source_rank = {"source": 0, "competitor": 1, "fact": 2, "mixed": 3, "brand_intake": 4}
    for item in sorted(
        candidates,
        key=lambda value: (
            -value.business_weight,
            source_rank.get(value.source_type, 5),
            value.stable_key,
        ),
    ):
        grouped[item.intent].append(item)

    available_intents = [intent for intent in INTENT_ORDER if grouped[intent]]
    if len(available_intents) < minimum_intents:
        raise ValueError(f"Prompt 候选只覆盖 {len(available_intents)} 类意图，低于要求 {minimum_intents}")

    selected: list[PromptCandidate] = []
    for intent in available_intents:
        if len(selected) >= limit:
            break
        selected.append(grouped[intent].pop(0))

    remaining = sorted(
        (item for group in grouped.values() for item in group),
        key=lambda value: (
            -value.business_weight,
            source_rank.get(value.source_type, 5),
            value.stable_key,
        ),
    )
    for item in remaining:
        if len(selected) >= limit:
            break
        selected.append(item)
    return selected
