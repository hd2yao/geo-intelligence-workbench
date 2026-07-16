from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import BrandInput, CompetitorCandidate, FactCandidate, PromptCandidate, SourceRecord
from app.core.prompts import generate_prompt_universe, normalize_prompt, select_baseline_prompts
from app.models import Brand
from app.models.geo_v1 import (
    CompetitorEvidenceV1,
    DemandSignalV1,
    PromptItemV1,
    PromptProvenanceV1,
    PromptSetV1,
    ResearchFactV1,
    ResearchRunV1,
    ResearchSourceV1,
)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


@dataclass(frozen=True)
class ResearchSourceSpec:
    source_key: str
    source_type: str
    source_tier: str
    url: str
    title: str
    publisher: str
    status: str
    evidence_excerpt: str
    captured_at: datetime | None = None


@dataclass(frozen=True)
class ResearchFactSpec:
    fact_key: str
    category: str
    subject: str
    predicate: str
    value: str
    source_ids: tuple[str, ...]
    evidence_summary: str
    status: str = "approved"
    confidence: int = 90
    valid_at: datetime | None = None


@dataclass(frozen=True)
class DemandSignalSpec:
    signal_key: str
    channel: str
    theme: str
    user_language: str
    evidence_excerpt: str
    source_key: str
    strength: int = 3
    status: str = "confirmed"


@dataclass(frozen=True)
class CompetitorEvidenceSpec:
    competitor_name: str
    origin: str
    relationship: str
    review_status: str
    evidence_source_ids: tuple[str, ...]
    rationale: str
    search_overlap: int = 0
    semantic_similarity: int = 0
    market_overlap: int = 0
    source_diversity: int = 0


@dataclass(frozen=True)
class ResearchSnapshotSpec:
    name: str
    version: str
    brand_input: BrandInput
    sources: tuple[ResearchSourceSpec, ...]
    facts: tuple[ResearchFactSpec, ...]
    demand_signals: tuple[DemandSignalSpec, ...]
    competitors: tuple[CompetitorEvidenceSpec, ...]
    gaps: tuple[dict, ...] = field(default_factory=tuple)
    scope: dict = field(default_factory=dict)


def compute_research_gate(
    *,
    reachable_sources: int,
    source_tiers: set[str],
    approved_facts: int,
    confirmed_demand_signals: int,
    confirmed_competitors: int,
    candidate_prompts: int,
    sourced_prompts: int,
    prompt_set_status: str,
) -> dict:
    checks = [
        {
            "key": "source_depth",
            "label": "可访问来源",
            "passed": reachable_sources >= 10,
            "value": reachable_sources,
            "required": 10,
        },
        {
            "key": "source_layers",
            "label": "四层信源覆盖",
            "passed": {"official", "authoritative", "media", "community"}.issubset(source_tiers),
            "value": len(source_tiers),
            "required": 4,
        },
        {
            "key": "approved_facts",
            "label": "有来源事实",
            "passed": approved_facts >= 15,
            "value": approved_facts,
            "required": 15,
        },
        {
            "key": "demand_signals",
            "label": "已确认需求信号",
            "passed": confirmed_demand_signals >= 6,
            "value": confirmed_demand_signals,
            "required": 6,
        },
        {
            "key": "competitor_evidence",
            "label": "已确认竞品",
            "passed": confirmed_competitors >= 5,
            "value": confirmed_competitors,
            "required": 5,
        },
        {
            "key": "prompt_universe",
            "label": "问题候选",
            "passed": candidate_prompts >= 24 and sourced_prompts == candidate_prompts,
            "value": candidate_prompts,
            "required": 24,
        },
    ]
    blockers = [f"{item['label']}未达到研究门槛" for item in checks if not item["passed"]]
    research_complete = not blockers
    if research_complete and prompt_set_status != "published":
        blockers.append("Prompt Set 尚未人工发布")
    return {
        "research_complete": research_complete,
        "prompt_set_status": prompt_set_status,
        "ai_sampling_allowed": research_complete and prompt_set_status == "published",
        "checks": checks,
        "blockers": blockers,
    }


def _core_source_type(source: ResearchSourceSpec) -> str:
    if source.source_tier == "official":
        return "own"
    if source.source_tier in {"authoritative", "media"}:
        return "earned"
    if source.source_tier == "community":
        return "community"
    return "search_result"


def _prompt_provenance(
    *,
    intent: str,
    sources: tuple[ResearchSourceSpec, ...],
    facts: tuple[ResearchFactSpec, ...],
    demand_signals: tuple[DemandSignalSpec, ...],
    competitors: tuple[CompetitorEvidenceSpec, ...],
) -> tuple[list[str], list[str], list[str]]:
    official = [item.source_key for item in sources if item.source_tier == "official" and item.status == "reachable"]
    external = [item.source_key for item in sources if item.source_tier in {"authoritative", "media"} and item.status == "reachable"]
    demand_source_keys = [item.source_key for item in demand_signals if item.status == "confirmed"]
    competitor_source_keys = [source_id for item in competitors for source_id in item.evidence_source_ids]

    if intent in {"pain_discovery", "selection_criteria", "scenario_recommendation"}:
        source_ids = demand_source_keys[:4] + official[:3]
        fact_categories = {"product", "service", "network", "industry_context"}
    elif intent == "comparison_alternative":
        source_ids = competitor_source_keys[:6] + official[:2]
        fact_categories = {"product", "service", "network", "company"}
    elif intent in {"trust_risk", "brand_validation"}:
        source_ids = official[:4] + external[:4]
        fact_categories = {"company", "service", "network", "industry_context", "product"}
    else:
        source_ids = official[:3] + external[:2] + demand_source_keys[:3]
        fact_categories = {"company", "product", "service", "network"}

    source_ids = list(dict.fromkeys(source_ids))
    fact_keys = [item.fact_key for item in facts if item.status == "approved" and item.category in fact_categories][:6]
    signal_keys = [item.signal_key for item in demand_signals if item.status == "confirmed"][:4]
    return source_ids or official[:1], fact_keys, signal_keys


def _demand_prompt_candidates(
    brand: BrandInput,
    signals: tuple[DemandSignalSpec, ...],
) -> list[PromptCandidate]:
    intent_by_theme = {
        "家充条件": ("pain_discovery", "awareness"),
        "老旧小区": ("pain_discovery", "awareness"),
        "长途补能": ("scenario_recommendation", "consideration"),
        "BaaS 选择": ("decision_action", "decision"),
        "电池状态": ("trust_risk", "validation"),
        "补能成本": ("selection_criteria", "consideration"),
        "排队与可用性": ("trust_risk", "validation"),
        "换电体验": ("category_discovery", "awareness"),
        "质量与可靠性": ("trust_risk", "validation"),
        "售后服务": ("selection_criteria", "consideration"),
    }
    items: list[PromptCandidate] = []
    for signal in signals:
        if signal.status != "confirmed":
            continue
        intent, stage = intent_by_theme.get(signal.theme, ("pain_discovery", "awareness"))
        digest = hashlib.sha256(normalize_prompt(signal.user_language).encode("utf-8")).hexdigest()[:20]
        items.append(
            PromptCandidate(
                stable_key=f"prompt-{digest}",
                text=signal.user_language,
                standalone_rewrite=signal.user_language,
                intent=intent,
                journey_stage=stage,
                persona=brand.personas[0] if brand.personas else "目标用户",
                topic_cluster=signal.theme,
                market=brand.market,
                language=brand.language,
                business_weight=signal.strength,
                source_type="source",
                source_refs=[signal.source_key],
                brand_leakage=brand.name in signal.user_language,
                rationale=f"直接来自 {signal.channel} 渠道的已确认需求信号：{signal.evidence_excerpt}",
            )
        )
    return items


async def persist_research_snapshot(
    db: AsyncSession,
    brand: Brand,
    spec: ResearchSnapshotSpec,
) -> tuple[ResearchRunV1, PromptSetV1, bool]:
    existing = (
        await db.execute(
            select(ResearchRunV1).where(
                ResearchRunV1.brand_id == brand.id,
                ResearchRunV1.version == spec.version,
            )
        )
    ).scalar_one_or_none()
    if existing:
        prompt_set = (
            await db.execute(
                select(PromptSetV1)
                .where(
                    PromptSetV1.brand_id == brand.id,
                    PromptSetV1.version == spec.version,
                    PromptSetV1.source == "research_snapshot",
                )
                .order_by(PromptSetV1.id.desc())
            )
        ).scalars().first()
        if not prompt_set:
            raise RuntimeError("研究快照存在，但来源驱动 Prompt Set 缺失")
        return existing, prompt_set, False

    captured_at = max(
        (item.captured_at for item in spec.sources if item.captured_at),
        default=datetime.utcnow(),
    )
    run = ResearchRunV1(
        brand_id=brand.id,
        name=spec.name,
        version=spec.version,
        status="completed",
        scope_json=_json(spec.scope),
        gaps_json=_json(spec.gaps),
        started_at=captured_at,
        completed_at=captured_at,
        created_at=captured_at,
    )
    db.add(run)
    await db.flush()

    persisted_sources: dict[str, ResearchSourceV1] = {}
    for source in spec.sources:
        persisted = ResearchSourceV1(
            research_run_id=run.id,
            brand_id=brand.id,
            source_key=source.source_key,
            source_type=source.source_type,
            source_tier=source.source_tier,
            url=source.url,
            title=source.title,
            publisher=source.publisher,
            status=source.status,
            evidence_excerpt=source.evidence_excerpt,
            content_hash=hashlib.sha256(source.evidence_excerpt.encode("utf-8")).hexdigest(),
            captured_at=source.captured_at or captured_at,
        )
        db.add(persisted)
        persisted_sources[source.source_key] = persisted
    await db.flush()

    for fact in spec.facts:
        db.add(
            ResearchFactV1(
                research_run_id=run.id,
                brand_id=brand.id,
                fact_key=fact.fact_key,
                category=fact.category,
                subject=fact.subject,
                predicate=fact.predicate,
                value=fact.value,
                status=fact.status,
                confidence=fact.confidence,
                source_ids=_json(fact.source_ids),
                evidence_summary=fact.evidence_summary,
                valid_at=fact.valid_at,
                created_at=captured_at,
            )
        )

    for signal in spec.demand_signals:
        source = persisted_sources.get(signal.source_key)
        db.add(
            DemandSignalV1(
                research_run_id=run.id,
                brand_id=brand.id,
                signal_key=signal.signal_key,
                channel=signal.channel,
                theme=signal.theme,
                user_language=signal.user_language,
                evidence_excerpt=signal.evidence_excerpt,
                source_id=source.id if source else None,
                strength=signal.strength,
                status=signal.status,
                captured_at=captured_at,
            )
        )

    for competitor in spec.competitors:
        db.add(
            CompetitorEvidenceV1(
                research_run_id=run.id,
                brand_id=brand.id,
                competitor_name=competitor.competitor_name,
                origin=competitor.origin,
                relationship=competitor.relationship,
                review_status=competitor.review_status,
                evidence_source_ids=_json(competitor.evidence_source_ids),
                search_overlap=competitor.search_overlap,
                semantic_similarity=competitor.semantic_similarity,
                market_overlap=competitor.market_overlap,
                source_diversity=competitor.source_diversity,
                rationale=competitor.rationale,
            )
        )

    core_sources = [
        SourceRecord(
            source_id=item.source_key,
            source_type=_core_source_type(item),
            url=item.url,
            title=item.title,
            evidence_excerpt=item.evidence_excerpt,
            status=item.status,
            captured_at=item.captured_at,
        )
        for item in spec.sources
    ]
    core_facts = [
        FactCandidate(
            subject=item.subject,
            predicate=item.predicate,
            value=item.value,
            source_ids=list(item.source_ids),
            status=item.status,
            confidence=item.confidence / 100,
            valid_from=item.valid_at,
        )
        for item in spec.facts
    ]
    core_competitors = [
        CompetitorCandidate(
            name=item.competitor_name,
            origin=item.origin,
            relationship=item.relationship,
            review_status=item.review_status,
            search_overlap=item.search_overlap / 100,
            semantic_similarity=item.semantic_similarity / 100,
            market_overlap=item.market_overlap / 100,
            source_diversity=item.source_diversity / 100,
            candidate_score=(item.search_overlap + item.semantic_similarity + item.market_overlap + item.source_diversity) / 400,
        )
        for item in spec.competitors
    ]
    demand_candidates = _demand_prompt_candidates(spec.brand_input, spec.demand_signals)
    template_candidates = generate_prompt_universe(spec.brand_input, core_facts, core_competitors, core_sources)
    seen = {normalize_prompt(item.text) for item in demand_candidates}
    candidates = demand_candidates + [
        item for item in template_candidates if normalize_prompt(item.text) not in seen
    ]
    baseline_keys = {item.stable_key for item in select_baseline_prompts(candidates, limit=12, minimum_intents=6)}
    prompt_set = PromptSetV1(
        brand_id=brand.id,
        name=f"{brand.name} 来源驱动问题宇宙",
        version=spec.version,
        status="candidate",
        source="research_snapshot",
        research_goal="在 AI 采样前，用公开事实、用户需求与竞品证据建立可审查的问题基线。",
        created_at=captured_at,
    )
    db.add(prompt_set)
    await db.flush()

    for candidate in candidates:
        item = PromptItemV1(
            prompt_set_id=prompt_set.id,
            text=candidate.text,
            intent=candidate.intent,
            journey_stage=candidate.journey_stage,
            priority=max(1, 6 - candidate.business_weight),
            rationale=candidate.rationale,
            is_active=candidate.stable_key in baseline_keys,
            created_at=captured_at,
        )
        db.add(item)
        await db.flush()
        source_ids, fact_keys, signal_keys = _prompt_provenance(
            intent=candidate.intent,
            sources=spec.sources,
            facts=spec.facts,
            demand_signals=spec.demand_signals,
            competitors=spec.competitors,
        )
        matched_signal = next(
            (signal for signal in spec.demand_signals if signal.user_language == candidate.text),
            None,
        )
        if matched_signal:
            source_ids = list(dict.fromkeys([matched_signal.source_key, *source_ids[:3]]))
            signal_keys = [matched_signal.signal_key]
        db.add(
            PromptProvenanceV1(
                prompt_id=item.id,
                research_run_id=run.id,
                source_ids=_json(source_ids),
                fact_keys=_json(fact_keys),
                demand_signal_keys=_json(signal_keys),
                generation_reason=(
                    f"从已确认需求信号 {matched_signal.signal_key} 直接转译；保留用户语言与原始渠道。"
                    if matched_signal
                    else f"{candidate.rationale} 来源类型：{candidate.source_type}。"
                ),
            )
        )

    await db.commit()
    return run, prompt_set, True
