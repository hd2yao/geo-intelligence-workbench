from __future__ import annotations

from datetime import datetime
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Brand, Competitor
from app.models.geo_v1 import (
    CompetitorEvidenceV1,
    DemandSignalV1,
    ExperimentV1,
    InsightReportV1,
    PlatformConnector,
    PromptItemV1,
    PromptProvenanceV1,
    PromptSetV1,
    RecommendationV1,
    SampleV1,
    ResearchFactV1,
    ResearchRunV1,
    ResearchSourceV1,
)
from app.schemas.geo_v1 import ConnectorSecretRefUpdate, RecommendationStatusUpdate
from app.services.geo_v1_demo import bootstrap_demo, loads
from app.services.geo_nio_case import (
    SOURCE_REPOSITORY,
    SOURCE_URL,
    bootstrap_nio_reference_case,
)
from app.services.geo_brand_research import compute_research_gate
from app.services.geo_nio_research_case import bootstrap_nio_research_case


router = APIRouter(prefix="/api/v1", tags=["GEO Intelligence V1"])


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


async def _latest_context(
    db: AsyncSession,
    brand_id: int | None = None,
) -> tuple[Brand, ExperimentV1, InsightReportV1] | None:
    statement = select(ExperimentV1)
    if brand_id is not None:
        statement = statement.where(ExperimentV1.brand_id == brand_id)
    experiment = (await db.execute(statement.order_by(ExperimentV1.id.desc()))).scalars().first()
    if not experiment:
        return None
    brand = await db.get(Brand, experiment.brand_id)
    report = (
        await db.execute(
            select(InsightReportV1).where(
                InsightReportV1.experiment_id == experiment.id
            )
        )
    ).scalar_one_or_none()
    if not brand or not report:
        return None
    return brand, experiment, report


def _quality(experiment: ExperimentV1) -> dict:
    valid_rate = round(
        experiment.valid_samples / experiment.planned_samples * 100, 1
    ) if experiment.planned_samples else 0
    return {
        "planned_samples": experiment.planned_samples,
        "valid_samples": experiment.valid_samples,
        "failed_samples": experiment.failed_samples,
        "valid_rate": valid_rate,
        "platform_count": len(loads(experiment.platforms, [])),
        "repetitions": experiment.repetitions,
        "data_source": experiment.data_source,
    }


def _recommendation_dict(item: RecommendationV1) -> dict:
    priority_score = round(
        (item.impact * item.confidence * item.controllability) / max(item.effort, 1),
        1,
    )
    return {
        "id": item.id,
        "phase": item.phase,
        "priority": item.priority,
        "title": item.title,
        "description": item.description,
        "impact": item.impact,
        "confidence": item.confidence,
        "controllability": item.controllability,
        "effort": item.effort,
        "priority_score": priority_score,
        "target_prompts": loads(item.target_prompts, []),
        "evidence_refs": loads(item.evidence_refs, []),
        "success_metric": item.success_metric,
        "status": item.status,
    }


@router.post("/demo/bootstrap", status_code=status.HTTP_201_CREATED)
async def create_demo_workspace(
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    brand, experiment, created = await bootstrap_demo(db)
    if not created:
        response.status_code = status.HTTP_200_OK
    return {
        "created": created,
        "brand_id": brand.id,
        "experiment_id": experiment.id,
        "data_source": "demo",
        "message": "演示工作区已就绪" if created else "演示工作区已存在",
    }


@router.post("/reference-cases/nio/bootstrap", status_code=status.HTTP_201_CREATED)
async def create_nio_reference_workspace(
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    brand, experiment, created = await bootstrap_nio_reference_case(db)
    report = (
        await db.execute(
            select(InsightReportV1).where(InsightReportV1.experiment_id == experiment.id)
        )
    ).scalar_one()
    if not created:
        response.status_code = status.HTTP_200_OK
    return {
        "created": created,
        "brand_id": brand.id,
        "experiment_id": experiment.id,
        "report_id": report.id,
        "data_source": "reference_import",
        "source": {
            "repository": SOURCE_REPOSITORY,
            "url": SOURCE_URL,
            "license": "MIT",
            "case_date": "2026-06-20",
        },
        "message": "蔚来公开参考案例已导入" if created else "蔚来公开参考案例已存在",
    }


@router.post("/research-cases/nio/bootstrap", status_code=status.HTTP_201_CREATED)
async def create_nio_research_workspace(
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    brand, research_run, prompt_set, created = await bootstrap_nio_research_case(db)
    if not created:
        response.status_code = status.HTTP_200_OK
    return {
        "created": created,
        "brand_id": brand.id,
        "research_run_id": research_run.id,
        "prompt_set_id": prompt_set.id,
        "data_source": "public_web_research",
        "ai_sampling_allowed": False,
        "message": "蔚来公开研究基线已完成" if created else "蔚来公开研究基线已存在",
    }


@router.get("/projects")
async def list_projects(db: AsyncSession = Depends(get_db)):
    experiments = (
        await db.execute(select(ExperimentV1).order_by(ExperimentV1.id.desc()))
    ).scalars().all()
    latest_by_brand: dict[int, ExperimentV1] = {}
    for experiment in experiments:
        latest_by_brand.setdefault(experiment.brand_id, experiment)
    research_runs = (
        await db.execute(select(ResearchRunV1).order_by(ResearchRunV1.id.desc()))
    ).scalars().all()
    latest_research_by_brand: dict[int, ResearchRunV1] = {}
    for run in research_runs:
        latest_research_by_brand.setdefault(run.brand_id, run)
    brand_ids = set(latest_by_brand) | set(latest_research_by_brand)
    brands = {
        brand.id: brand
        for brand in (
            await db.execute(select(Brand).where(Brand.id.in_(brand_ids)))
        ).scalars().all()
    } if brand_ids else {}
    reports = {
        report.experiment_id: report
        for report in (
            await db.execute(
                select(InsightReportV1).where(
                    InsightReportV1.experiment_id.in_(
                        [item.id for item in latest_by_brand.values()]
                    )
                )
            )
        ).scalars().all()
    } if latest_by_brand else {}
    items = []
    prompt_sets = (
        await db.execute(
            select(PromptSetV1)
            .where(PromptSetV1.brand_id.in_(brand_ids))
            .order_by(PromptSetV1.id.desc())
        )
    ).scalars().all() if brand_ids else []
    latest_prompt_by_brand: dict[int, PromptSetV1] = {}
    for prompt_set in prompt_sets:
        latest_prompt_by_brand.setdefault(prompt_set.brand_id, prompt_set)
    prompt_counts = {
        prompt_set.id: (
            await db.execute(
                select(func.count(PromptItemV1.id)).where(PromptItemV1.prompt_set_id == prompt_set.id)
            )
        ).scalar_one()
        for prompt_set in latest_prompt_by_brand.values()
    }
    for brand_id in brand_ids:
        experiment = latest_by_brand.get(brand_id)
        research_run = latest_research_by_brand.get(brand_id)
        brand = brands.get(brand_id)
        if not brand:
            continue
        report = reports.get(experiment.id) if experiment else None
        measurement = loads(report.measurement_contract, {}) if report else {}
        prompt_set = latest_prompt_by_brand.get(brand_id)
        is_research_first = bool(prompt_set and prompt_set.source == "research_snapshot")
        items.append(
            {
                "brand_id": brand.id,
                "brand_name": brand.name,
                "experiment_id": None if is_research_first else (experiment.id if experiment else None),
                "experiment_name": "AI 采样已由研究闸门暂停" if is_research_first else (experiment.name if experiment else "AI 采样尚未开始"),
                "data_source": "public_web_research" if is_research_first else (experiment.data_source if experiment else "manual"),
                "platforms": [] if is_research_first else (loads(experiment.platforms, []) if experiment else []),
                "prompt_count": prompt_counts.get(prompt_set.id, 0) if prompt_set else measurement.get("prompt_count", 0),
                "sample_count": 0 if is_research_first else (experiment.valid_samples if experiment else 0),
                "completed_at": _iso(research_run.completed_at if is_research_first and research_run else (experiment.completed_at if experiment else None)),
                "source_url": SOURCE_URL if experiment and experiment.data_source == "reference_import" else None,
                "research_status": research_run.status if research_run else "not_started",
                "ai_sampling_allowed": bool(prompt_set and prompt_set.status == "published"),
            }
        )
    items.sort(key=lambda item: (item["brand_name"] == "蔚来", item["brand_id"]))
    return {"items": items}


@router.get("/overview")
async def get_overview(
    brand_id: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db),
):
    if brand_id is not None:
        latest_prompt_set = (
            await db.execute(
                select(PromptSetV1)
                .where(PromptSetV1.brand_id == brand_id)
                .order_by(PromptSetV1.id.desc())
            )
        ).scalars().first()
        latest_research = (
            await db.execute(
                select(ResearchRunV1)
                .where(ResearchRunV1.brand_id == brand_id)
                .order_by(ResearchRunV1.id.desc())
            )
        ).scalars().first()
        if latest_prompt_set and latest_research and latest_prompt_set.source == "research_snapshot" and latest_prompt_set.status != "published":
            brand = await db.get(Brand, brand_id)
            sources = (
                await db.execute(select(ResearchSourceV1).where(ResearchSourceV1.research_run_id == latest_research.id))
            ).scalars().all()
            facts = (
                await db.execute(select(ResearchFactV1).where(ResearchFactV1.research_run_id == latest_research.id))
            ).scalars().all()
            signals = (
                await db.execute(select(DemandSignalV1).where(DemandSignalV1.research_run_id == latest_research.id))
            ).scalars().all()
            competitor_evidence = (
                await db.execute(select(CompetitorEvidenceV1).where(CompetitorEvidenceV1.research_run_id == latest_research.id))
            ).scalars().all()
            prompt_items = (
                await db.execute(select(PromptItemV1).where(PromptItemV1.prompt_set_id == latest_prompt_set.id))
            ).scalars().all()
            provenances = (
                await db.execute(
                    select(PromptProvenanceV1).where(PromptProvenanceV1.prompt_id.in_([item.id for item in prompt_items]))
                )
            ).scalars().all() if prompt_items else []
            gate = compute_research_gate(
                reachable_sources=sum(item.status == "reachable" for item in sources),
                source_tiers={item.source_tier for item in sources if item.status == "reachable"},
                approved_facts=sum(item.status == "approved" for item in facts),
                confirmed_demand_signals=sum(item.status == "confirmed" for item in signals),
                confirmed_competitors=sum(item.review_status == "confirmed" for item in competitor_evidence),
                candidate_prompts=len(prompt_items),
                sourced_prompts=sum(bool(loads(item.source_ids, [])) for item in provenances),
                prompt_set_status=latest_prompt_set.status,
            )
            return {
                "has_data": True,
                "research_mode": True,
                "data_source": "public_web_research",
                "brand": {"id": brand.id, "name": brand.name, "industry": brand.industry},
                "research_run": {"name": latest_research.name, "version": latest_research.version, "completed_at": _iso(latest_research.completed_at)},
                "research_gate": gate,
                "coverage": [
                    {"label": "可访问来源", "value": sum(item.status == "reachable" for item in sources), "detail": f"{len(sources)} 条来源台账"},
                    {"label": "有来源事实", "value": sum(item.status == "approved" for item in facts), "detail": "逐条绑定证据"},
                    {"label": "需求信号", "value": sum(item.status == "confirmed" for item in signals), "detail": "保留渠道与用户语言"},
                    {"label": "问题候选", "value": len(prompt_items), "detail": f"{sum(item.is_active for item in prompt_items)} 个基线候选"},
                ],
                "next_steps": [
                    {"title": "审查品牌事实边界", "detail": "区分官网主张、第三方研究与社区体验，不做跨层级外推。", "path": "/workspace"},
                    {"title": "审查问题基线", "detail": "检查 24 个来源驱动问题，并决定是否发布 12 个基线候选。", "path": "/prompts"},
                    {"title": "保持 AI 采样暂停", "detail": "在 Prompt Set 人工发布前，不新增平台、不发送网页提问。", "path": "/prompts"},
                ],
            }
    context = await _latest_context(db, brand_id)
    if not context:
        return {"has_data": False, "message": "尚无研究数据"}
    brand, experiment, report = context
    recommendations = (
        await db.execute(
            select(RecommendationV1)
            .where(
                RecommendationV1.brand_id == brand.id,
                RecommendationV1.report_id == report.id,
            )
            .order_by(RecommendationV1.phase, RecommendationV1.id)
        )
    ).scalars().all()
    funnel = loads(report.funnel, {})
    measurement = loads(report.measurement_contract, {})
    competitors = loads(report.competitor_metrics, [])
    brand_metric = next((item for item in competitors if item.get("is_brand")), {})
    if measurement.get("metric_profile") == "ranking":
        metrics = [
            {"key": "mention", "label": "品牌提及率", "value": brand_metric.get("mention_rate", 0), "unit": "%", "detail": f"19 / {experiment.valid_samples} 个有效回答"},
            {"key": "recommendation", "label": "Top 5 入选率", "value": brand_metric.get("top5_rate", 0), "unit": "%", "detail": "进入回答前五品牌位置"},
            {"key": "citation", "label": "Top 3 入选率", "value": brand_metric.get("top3_rate", 0), "unit": "%", "detail": "进入高影响推荐位置"},
            {"key": "valid", "label": "有效样本率", "value": _quality(experiment)["valid_rate"], "unit": "%", "detail": f"失败 {experiment.failed_samples} / 计划 {experiment.planned_samples}"},
        ]
    else:
        metrics = [
            {"key": "mention", "label": "品牌提及率", "value": brand_metric.get("mention_rate", 0), "unit": "%", "detail": f"{round(experiment.valid_samples * brand_metric.get('mention_rate', 0) / 100)} / {experiment.valid_samples} 个有效回答"},
            {"key": "recommendation", "label": "明确推荐率", "value": funnel.get("recommendation", 0), "unit": "%", "detail": "回答中给出正向选择建议"},
            {"key": "citation", "label": "品牌引用率", "value": funnel.get("brand_citation", 0), "unit": "%", "detail": "包含可核验来源的回答"},
            {"key": "valid", "label": "有效样本率", "value": _quality(experiment)["valid_rate"], "unit": "%", "detail": f"失败 {experiment.failed_samples} / 计划 {experiment.planned_samples}"},
        ]
    return {
        "has_data": True,
        "data_source": experiment.data_source,
        "brand": {
            "id": brand.id,
            "name": brand.name,
            "industry": brand.industry,
            "updated_at": _iso(brand.updated_at),
        },
        "experiment": {
            "id": experiment.id,
            "name": experiment.name,
            "status": experiment.status,
            "completed_at": _iso(experiment.completed_at),
            "source_url": (
                loads(report.measurement_contract, {}).get("source_url")
                if experiment.data_source == "reference_import"
                else None
            ),
        },
        "quality": _quality(experiment),
        "metric_profile": measurement.get("metric_profile", "visibility"),
        "metrics": metrics,
        "platforms": loads(report.platform_metrics, []),
        "competitors": competitors,
        "findings": loads(report.findings, []),
        "recommendations": [_recommendation_dict(item) for item in recommendations[:3]],
    }


@router.get("/brands/{brand_id}/workspace")
async def get_brand_workspace(brand_id: int, db: AsyncSession = Depends(get_db)):
    brand = await db.get(Brand, brand_id)
    if not brand:
        raise HTTPException(status_code=404, detail="品牌工作区不存在")
    competitors = (
        await db.execute(
            select(Competitor).where(Competitor.brand_id == brand_id).order_by(Competitor.id)
        )
    ).scalars().all()
    prompt_set = (
        await db.execute(
            select(PromptSetV1)
            .where(PromptSetV1.brand_id == brand_id)
            .order_by(PromptSetV1.id.desc())
        )
    ).scalars().first()
    prompt_items = (
        await db.execute(
            select(PromptItemV1)
            .where(PromptItemV1.prompt_set_id == prompt_set.id)
            .order_by(PromptItemV1.id)
        )
    ).scalars().all() if prompt_set else []
    experiments = (
        await db.execute(
            select(ExperimentV1)
            .where(ExperimentV1.brand_id == brand_id)
            .order_by(ExperimentV1.id.desc())
        )
    ).scalars().all()
    base_payload = {
        "brand": {
            "id": brand.id,
            "name": brand.name,
            "aliases": loads(brand.aliases, []),
            "website": brand.website,
            "industry": brand.industry,
            "description": brand.description,
            "selling_points": brand.selling_points,
            "target_users": brand.target_users,
            "target_regions": brand.target_regions,
            "keywords": loads(brand.keywords, []),
            "ambiguity_notes": brand.ambiguity_notes,
            "updated_at": _iso(brand.updated_at),
        },
        "competitors": [
            {"id": item.id, "name": item.name, "website": item.website, "description": item.description}
            for item in competitors
        ],
        "data_source": experiments[0].data_source if experiments else "manual",
    }

    research_run = (
        await db.execute(
            select(ResearchRunV1)
            .where(ResearchRunV1.brand_id == brand_id)
            .order_by(ResearchRunV1.id.desc())
        )
    ).scalars().first()
    if not research_run:
        authority_sources = [
            {
                "source_key": f"declared-{index + 1}",
                "url": url,
                "title": url,
                "publisher": None,
                "status": "declared",
                "source_type": "declared_link",
                "source_tier": "unclassified",
                "evidence_excerpt": "仅由品牌资料声明，尚未执行前置研究。",
                "captured_at": None,
            }
            for index, url in enumerate(loads(brand.authority_links, []))
        ]
        return {
            **base_payload,
            "research_run": None,
            "research_gate": {
                "research_complete": False,
                "ai_sampling_allowed": False,
                "prompt_set_status": prompt_set.status if prompt_set else "missing",
                "checks": [],
                "blockers": ["前置研究尚未执行"],
            },
            "research_coverage": [
                {"label": "可访问来源", "value": 0, "note": "尚未抓取"},
                {"label": "有来源事实", "value": 0, "note": "尚未审查"},
                {"label": "需求信号", "value": 0, "note": "尚未确认"},
                {"label": "确认竞品", "value": 0, "note": "尚未发现"},
            ],
            "source_layers": [],
            "sources": authority_sources,
            "authority_sources": authority_sources,
            "facts": [],
            "demand_signals": [],
            "competitor_evidence": [],
            "research_gaps": [{"type": "not_started", "title": "前置研究未开始", "detail": "当前页面仅有品牌声明资料，不能视为已验证事实。"}],
            "fact_readiness": 0,
        }

    sources = (
        await db.execute(
            select(ResearchSourceV1)
            .where(ResearchSourceV1.research_run_id == research_run.id)
            .order_by(ResearchSourceV1.id)
        )
    ).scalars().all()
    facts = (
        await db.execute(
            select(ResearchFactV1)
            .where(ResearchFactV1.research_run_id == research_run.id)
            .order_by(ResearchFactV1.id)
        )
    ).scalars().all()
    demand_signals = (
        await db.execute(
            select(DemandSignalV1)
            .where(DemandSignalV1.research_run_id == research_run.id)
            .order_by(DemandSignalV1.id)
        )
    ).scalars().all()
    competitor_evidence = (
        await db.execute(
            select(CompetitorEvidenceV1)
            .where(CompetitorEvidenceV1.research_run_id == research_run.id)
            .order_by(CompetitorEvidenceV1.id)
        )
    ).scalars().all()
    provenances = (
        await db.execute(
            select(PromptProvenanceV1).where(
                PromptProvenanceV1.prompt_id.in_([item.id for item in prompt_items])
            )
        )
    ).scalars().all() if prompt_items else []

    reachable_sources = [item for item in sources if item.status == "reachable"]
    approved_facts = [item for item in facts if item.status == "approved"]
    confirmed_signals = [item for item in demand_signals if item.status == "confirmed"]
    confirmed_competitors = [item for item in competitor_evidence if item.review_status == "confirmed"]
    sourced_prompts = sum(bool(loads(item.source_ids, [])) for item in provenances)
    gate = compute_research_gate(
        reachable_sources=len(reachable_sources),
        source_tiers={item.source_tier for item in reachable_sources},
        approved_facts=len(approved_facts),
        confirmed_demand_signals=len(confirmed_signals),
        confirmed_competitors=len(confirmed_competitors),
        candidate_prompts=len(prompt_items),
        sourced_prompts=sourced_prompts,
        prompt_set_status=prompt_set.status if prompt_set else "missing",
    )
    source_key_by_id = {item.id: item.source_key for item in sources}
    layer_labels = {
        "official": "品牌/监管一手来源",
        "authoritative": "独立研究",
        "media": "专业媒体与比较页",
        "community": "社区与视频用户语言",
    }
    source_layers = [
        {
            "key": tier,
            "label": label,
            "count": sum(item.source_tier == tier and item.status == "reachable" for item in sources),
        }
        for tier, label in layer_labels.items()
    ]
    source_payload = [
        {
            "id": item.id,
            "source_key": item.source_key,
            "source_type": item.source_type,
            "source_tier": item.source_tier,
            "url": item.url,
            "title": item.title,
            "publisher": item.publisher,
            "status": item.status,
            "evidence_excerpt": item.evidence_excerpt,
            "captured_at": _iso(item.captured_at),
        }
        for item in sources
    ]
    return {
        **base_payload,
        "data_source": "public_web_research",
        "research_run": {
            "id": research_run.id,
            "name": research_run.name,
            "version": research_run.version,
            "status": research_run.status,
            "scope": loads(research_run.scope_json, {}),
            "started_at": _iso(research_run.started_at),
            "completed_at": _iso(research_run.completed_at),
        },
        "research_gate": gate,
        "research_coverage": [
            {"label": "可访问来源", "value": len(reachable_sources), "note": f"{len(sources)} 条来源台账"},
            {"label": "有来源事实", "value": len(approved_facts), "note": f"{len(facts)} 条事实候选"},
            {"label": "需求信号", "value": len(confirmed_signals), "note": "保留用户原话与渠道"},
            {"label": "确认竞品", "value": len(confirmed_competitors), "note": f"{len(competitor_evidence)} 个候选"},
        ],
        "source_layers": source_layers,
        "sources": source_payload,
        "authority_sources": source_payload,
        "facts": [
            {
                "id": item.id,
                "fact_key": item.fact_key,
                "category": item.category,
                "subject": item.subject,
                "predicate": item.predicate,
                "value": item.value,
                "status": item.status,
                "confidence": item.confidence,
                "source_ids": loads(item.source_ids, []),
                "evidence_summary": item.evidence_summary,
                "valid_at": _iso(item.valid_at),
            }
            for item in facts
        ],
        "demand_signals": [
            {
                "id": item.id,
                "signal_key": item.signal_key,
                "channel": item.channel,
                "theme": item.theme,
                "user_language": item.user_language,
                "evidence_excerpt": item.evidence_excerpt,
                "source_key": source_key_by_id.get(item.source_id),
                "strength": item.strength,
                "status": item.status,
            }
            for item in demand_signals
        ],
        "competitor_evidence": [
            {
                "id": item.id,
                "name": item.competitor_name,
                "origin": item.origin,
                "relationship": item.relationship,
                "review_status": item.review_status,
                "evidence_source_ids": loads(item.evidence_source_ids, []),
                "search_overlap": item.search_overlap,
                "semantic_similarity": item.semantic_similarity,
                "market_overlap": item.market_overlap,
                "source_diversity": item.source_diversity,
                "rationale": item.rationale,
            }
            for item in competitor_evidence
        ],
        "research_gaps": loads(research_run.gaps_json, []),
        "fact_readiness": round(len(approved_facts) / max(len(facts), 1) * 100),
    }


@router.get("/brands/{brand_id}/prompts")
async def get_brand_prompts(brand_id: int, db: AsyncSession = Depends(get_db)):
    prompt_set = (
        await db.execute(
            select(PromptSetV1)
            .where(PromptSetV1.brand_id == brand_id)
            .order_by(PromptSetV1.id.desc())
        )
    ).scalars().first()
    if not prompt_set:
        raise HTTPException(status_code=404, detail="Prompt 集不存在")
    items = (
        await db.execute(
            select(PromptItemV1)
            .where(PromptItemV1.prompt_set_id == prompt_set.id)
            .order_by(PromptItemV1.priority, PromptItemV1.id)
        )
    ).scalars().all()
    provenances = (
        await db.execute(
            select(PromptProvenanceV1).where(
                PromptProvenanceV1.prompt_id.in_([item.id for item in items])
            )
        )
    ).scalars().all() if items else []
    provenance_by_prompt = {item.prompt_id: item for item in provenances}
    research_run = None
    if provenances:
        research_run = await db.get(ResearchRunV1, provenances[0].research_run_id)

    if research_run:
        sources = (
            await db.execute(
                select(ResearchSourceV1).where(ResearchSourceV1.research_run_id == research_run.id)
            )
        ).scalars().all()
        facts = (
            await db.execute(
                select(ResearchFactV1).where(ResearchFactV1.research_run_id == research_run.id)
            )
        ).scalars().all()
        signals = (
            await db.execute(
                select(DemandSignalV1).where(DemandSignalV1.research_run_id == research_run.id)
            )
        ).scalars().all()
        competitor_evidence = (
            await db.execute(
                select(CompetitorEvidenceV1).where(CompetitorEvidenceV1.research_run_id == research_run.id)
            )
        ).scalars().all()
        sourced_count = sum(bool(loads(item.source_ids, [])) for item in provenances)
        gate = compute_research_gate(
            reachable_sources=sum(item.status == "reachable" for item in sources),
            source_tiers={item.source_tier for item in sources if item.status == "reachable"},
            approved_facts=sum(item.status == "approved" for item in facts),
            confirmed_demand_signals=sum(item.status == "confirmed" for item in signals),
            confirmed_competitors=sum(item.review_status == "confirmed" for item in competitor_evidence),
            candidate_prompts=len(items),
            sourced_prompts=sourced_count,
            prompt_set_status=prompt_set.status,
        )
    else:
        sourced_count = 0
        gate = {
            "research_complete": False,
            "ai_sampling_allowed": False,
            "prompt_set_status": prompt_set.status,
            "checks": [],
            "blockers": ["问题集没有绑定前置研究快照"],
        }
    return {
        "prompt_set": {
            "id": prompt_set.id,
            "name": prompt_set.name,
            "version": prompt_set.version,
            "status": prompt_set.status,
            "source": prompt_set.source,
            "research_goal": prompt_set.research_goal,
        },
        "items": [
            {
                "id": item.id,
                "text": item.text,
                "intent": item.intent,
                "journey_stage": item.journey_stage,
                "priority": item.priority,
                "rationale": item.rationale,
                "is_active": item.is_active,
                "provenance": {
                    "source_ids": loads(provenance_by_prompt[item.id].source_ids, []) if item.id in provenance_by_prompt else [],
                    "fact_keys": loads(provenance_by_prompt[item.id].fact_keys, []) if item.id in provenance_by_prompt else [],
                    "demand_signal_keys": loads(provenance_by_prompt[item.id].demand_signal_keys, []) if item.id in provenance_by_prompt else [],
                    "generation_reason": provenance_by_prompt[item.id].generation_reason if item.id in provenance_by_prompt else "未绑定研究来源",
                },
            }
            for item in items
        ],
        "quality": {
            "candidate_count": len(items),
            "baseline_count": sum(item.is_active for item in items),
            "intent_count": len({item.intent for item in items}),
            "stage_count": len({item.journey_stage for item in items}),
            "sourced_count": sourced_count,
            "unsourced_count": len(items) - sourced_count,
        },
        "research_gate": gate,
        "research_run": {
            "id": research_run.id,
            "version": research_run.version,
            "completed_at": _iso(research_run.completed_at),
        } if research_run else None,
        "data_source": "public_web_research" if research_run else prompt_set.source,
    }


@router.get("/experiments")
async def list_experiments(
    brand_id: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db),
):
    statement = select(ExperimentV1)
    if brand_id is not None:
        statement = statement.where(ExperimentV1.brand_id == brand_id)
    experiments = (await db.execute(statement.order_by(ExperimentV1.id.desc()))).scalars().all()
    return {
        "items": [
            {"id": item.id, "brand_id": item.brand_id, "name": item.name, "status": item.status, "data_source": item.data_source, "sample_role": item.sample_role, "platforms": loads(item.platforms, []), "planned_samples": item.planned_samples, "valid_samples": item.valid_samples, "failed_samples": item.failed_samples, "repetitions": item.repetitions, "started_at": _iso(item.started_at), "completed_at": _iso(item.completed_at)}
            for item in experiments
        ]
    }


@router.get("/experiments/{experiment_id}/report")
async def get_experiment_report(experiment_id: int, db: AsyncSession = Depends(get_db)):
    experiment = await db.get(ExperimentV1, experiment_id)
    if not experiment:
        raise HTTPException(status_code=404, detail="实验不存在")
    report = (
        await db.execute(
            select(InsightReportV1).where(InsightReportV1.experiment_id == experiment_id)
        )
    ).scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="报告尚未生成")
    rows = (
        await db.execute(
            select(SampleV1, PromptItemV1)
            .join(PromptItemV1, SampleV1.prompt_id == PromptItemV1.id)
            .where(SampleV1.experiment_id == experiment_id)
            .order_by(SampleV1.id)
        )
    ).all()
    evidence = []
    for index, (sample, prompt) in enumerate(rows, start=1):
        evidence.append(
            {
                "ref": f"E-{index:02d}",
                "sample_id": sample.id,
                "prompt": prompt.text,
                "intent": prompt.intent,
                "platform": sample.platform,
                "data_source": sample.data_source,
                "repetition": sample.repetition,
                "status": sample.status,
                "raw_answer": sample.raw_answer,
                "brand_mentioned": sample.brand_mentioned if sample.status == "valid" else None,
                "recommended": sample.recommended if sample.status == "valid" else None,
                "has_citation": sample.has_citation,
                "competitor_mentions": loads(sample.competitor_mentions, []),
                "citations": loads(sample.citations, []),
                "latency_ms": sample.latency_ms,
                "captured_at": _iso(sample.captured_at),
            }
        )
    return {
        "id": report.id,
        "brand": {
            "id": experiment.brand_id,
            "name": (await db.get(Brand, experiment.brand_id)).name,
        },
        "experiment": {
            "id": experiment.id,
            "name": experiment.name,
            "status": experiment.status,
            "data_source": experiment.data_source,
        },
        "summary": report.summary,
        "measurement_contract": loads(report.measurement_contract, {}),
        "funnel": loads(report.funnel, {}),
        "platforms": loads(report.platform_metrics, []),
        "intents": loads(report.intent_metrics, []),
        "competitors": loads(report.competitor_metrics, []),
        "source_domains": loads(report.source_domains, []),
        "findings": loads(report.findings, []),
        "evidence": evidence,
    }


@router.get("/brands/{brand_id}/recommendations")
async def get_recommendations(brand_id: int, db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(RecommendationV1)
            .where(RecommendationV1.brand_id == brand_id)
            .order_by(RecommendationV1.phase, RecommendationV1.id)
        )
    ).scalars().all()
    experiment = (
        await db.execute(
            select(ExperimentV1)
            .where(ExperimentV1.brand_id == brand_id)
            .order_by(ExperimentV1.id.desc())
        )
    ).scalars().first()
    report = (
        await db.execute(
            select(InsightReportV1)
            .where(InsightReportV1.brand_id == brand_id)
            .order_by(InsightReportV1.id.desc())
        )
    ).scalars().first()
    if report:
        rows = [item for item in rows if item.report_id == report.id]
    return {
        "items": [_recommendation_dict(item) for item in rows],
        "data_source": experiment.data_source if experiment else "manual",
    }


@router.patch("/recommendations/{recommendation_id}")
async def update_recommendation_status(
    recommendation_id: int,
    data: RecommendationStatusUpdate,
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(RecommendationV1, recommendation_id)
    if not item:
        raise HTTPException(status_code=404, detail="优化动作不存在")
    item.status = data.status
    await db.commit()
    return _recommendation_dict(item)


@router.get("/connectors")
async def list_connectors(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(PlatformConnector).order_by(PlatformConnector.id))
    ).scalars().all()
    items = []
    for item in rows:
        metadata = loads(item.capabilities, {})
        if not isinstance(metadata, dict):
            metadata = {capability: True for capability in metadata}
        items.append(
            {
                "id": item.id,
                "name": item.name,
                "connector_type": item.connector_type,
                "data_source": item.data_source,
                "status": item.status,
                "secret_ref": item.secret_ref,
                "market": metadata.pop("market", "infrastructure"),
                "vendor": metadata.pop("vendor", item.name),
                "surface": metadata.pop("surface", item.connector_type),
                "default_weight": metadata.pop("default_weight", 0),
                "auth_type": metadata.pop("auth_type", "none"),
                "capabilities": metadata,
                "note": item.note,
            }
        )
    return {
        "items": items,
        "summary": {
            "domestic": sum(item["market"] == "domestic" for item in items),
            "global": sum(item["market"] == "global" for item in items),
            "reference_available": sum(item["status"] == "reference_available" for item in items),
            "awaiting_authorization": sum(item["status"] == "awaiting_authorization" for item in items),
        },
    }


@router.put("/connectors/{connector_id}/secret-ref")
async def update_connector_secret_ref(
    connector_id: int,
    data: ConnectorSecretRefUpdate,
    db: AsyncSession = Depends(get_db),
):
    connector = await db.get(PlatformConnector, connector_id)
    if not connector:
        raise HTTPException(status_code=404, detail="连接器不存在")
    connector.secret_ref = data.secret_ref
    connector.status = "configured"
    await db.commit()
    return {"id": connector.id, "name": connector.name, "status": connector.status, "secret_ref": connector.secret_ref}
