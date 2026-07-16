import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import AnalysisRun, AnalysisStage, Brand, EvidenceReuse, GEOProject
from app.models.geo_v1 import ExperimentV1, InsightReportV1, PlatformConnector, PromptItemV1, PromptSetV1, ResearchRunV1
from app.core.contracts import BrandInput
from app.schemas.workbench import (
    AnalysisRunCreate,
    AnalysisRunResponse,
    CheckpointCreate,
    IncrementalImpactPreview,
    IncrementalImpactResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectSummaryResponse,
    ProjectUpdate,
    ReportReviewCreate,
    ResearchSnapshotImport,
    RunAssetLinkCreate,
    StageResumeCreate,
    StageResponse,
)
from app.services.workbench.checkpoints import checkpoint_for_stage
from app.services.workbench.impact_analysis import analyze_incremental_impact
from app.services.workbench.reconnaissance import build_exploration_prompts, select_exploration_platform
from app.services.geo_platforms import ensure_platform_catalog
from app.services.geo_brand_research import (
    CompetitorEvidenceSpec,
    DemandSignalSpec,
    ResearchFactSpec,
    ResearchSnapshotSpec,
    ResearchSourceSpec,
    compute_research_gate,
    persist_research_snapshot,
)


router = APIRouter(prefix="/api/v1/workbench", tags=["GEO 项目工作台"])

STAGE_KEYS = (
    "scope_confirmation",
    "public_research",
    "research_synthesis",
    "prompt_planning",
    "ai_sampling",
    "diagnosis",
    "opportunity_planning",
    "report_review",
)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
NIO_AUDIT_PATH = PROJECT_ROOT / "output" / "diagnostic" / "nio-end-to-end-geo-audit.json"


def _stage_response(stage: AnalysisStage) -> StageResponse:
    return StageResponse(
        id=stage.id,
        stage_key=stage.stage_key,
        position=stage.position,
        status=stage.status,
        progress=stage.progress,
        reason=stage.reason,
        request_id=stage.request_id,
        input_refs=json.loads(stage.input_refs),
        output_refs=json.loads(stage.output_refs),
    )


async def _run_response(db: AsyncSession, run: AnalysisRun) -> AnalysisRunResponse:
    result = await db.execute(
        select(AnalysisStage)
        .where(AnalysisStage.analysis_run_id == run.id)
        .order_by(AnalysisStage.position)
    )
    return AnalysisRunResponse(
        id=run.id,
        project_id=run.project_id,
        parent_run_id=run.parent_run_id,
        version=run.version,
        run_type=run.run_type,
        status=run.status,
        current_stage=run.current_stage,
        input_snapshot=json.loads(run.input_snapshot),
        data_sources=json.loads(run.data_sources),
        created_at=run.created_at.replace(tzinfo=UTC) if run.created_at.tzinfo is None else run.created_at,
        stages=[_stage_response(item) for item in result.scalars().all()],
    )


async def _project_or_404(db: AsyncSession, project_id: int) -> tuple[GEOProject, Brand]:
    result = await db.execute(
        select(GEOProject, Brand)
        .join(Brand, Brand.id == GEOProject.brand_id)
        .where(GEOProject.id == project_id)
    )
    row = result.one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="品牌项目不存在")
    return row[0], row[1]


async def _run_or_404(db: AsyncSession, run_id: int) -> AnalysisRun:
    run = await db.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="分析运行不存在")
    return run


def _ensure_run_mutable(run: AnalysisRun) -> None:
    if run.status == "completed":
        raise HTTPException(status_code=409, detail="已完成运行为只读历史，请创建新版本")


async def _stages_by_key(db: AsyncSession, run_id: int) -> dict[str, AnalysisStage]:
    result = await db.execute(
        select(AnalysisStage).where(AnalysisStage.analysis_run_id == run_id)
    )
    return {item.stage_key: item for item in result.scalars().all()}


def _complete_stage(stage: AnalysisStage, output_refs: list[str]) -> None:
    stage.status = "completed"
    stage.progress = 100
    stage.reason = None
    stage.output_refs = json.dumps(output_refs, ensure_ascii=False)
    stage.completed_at = datetime.now(UTC).replace(tzinfo=None)


@router.get("/cases/nio-reference")
async def get_nio_reference_case():
    if not NIO_AUDIT_PATH.exists():
        raise HTTPException(status_code=404, detail="蔚来参考案例尚未导入")
    payload = json.loads(NIO_AUDIT_PATH.read_text(encoding="utf-8"))
    research = payload["research_foundation"]["snapshot"]
    diagnostic = payload["diagnostic"]
    summary = diagnostic["source_summary"]
    return {
        "slug": "nio-reference",
        "brand_name": "蔚来",
        "title": "蔚来端到端 GEO 公开案例审计",
        "data_source": "reference_import",
        "is_current_live_result": False,
        "captured_at": max(item["captured_at"] for item in research["sources"]),
        "provenance": payload["provenance"],
        "metrics": {
            "research_sources": len(research["sources"]),
            "facts": len(research["facts"]),
            "demand_signals": len(research["demand_signals"]),
            "competitors": len(research["competitors"]),
            "valid_samples": len(diagnostic["analyses"]),
            "citation_occurrences": summary["citation_occurrence_count"],
            "canonical_pages": summary["unique_url_count"],
            "domains": summary["unique_domain_count"],
            "claims": len(diagnostic["claims"]),
            "pending_review_edges": len(diagnostic["assessments"]),
        },
        "completeness": {
            "visible_snippets": len(diagnostic["source_documents"]),
            "full_source_bodies": 0,
            "claim_diagnosis": "preliminary",
        },
        "report_markdown": diagnostic["markdown"],
    }


@router.post("/projects", response_model=ProjectSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_project(data: ProjectCreate, db: AsyncSession = Depends(get_db)):
    brand = (
        await db.execute(select(Brand).where(Brand.name == data.brand_name).order_by(Brand.id))
    ).scalars().first()
    if brand is None:
        brand = Brand(name=data.brand_name, website=data.website, target_regions=data.region)
        db.add(brand)
        await db.flush()
    else:
        existing_project = (
            await db.execute(select(GEOProject).where(GEOProject.brand_id == brand.id))
        ).scalar_one_or_none()
        if existing_project is not None:
            raise HTTPException(status_code=409, detail="该品牌已经有工作台项目")
        if data.website and not brand.website:
            brand.website = data.website
        if data.region and not brand.target_regions:
            brand.target_regions = data.region
    project = GEOProject(
        brand_id=brand.id,
        default_region=data.region,
        default_language=data.language,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return ProjectSummaryResponse(
        id=project.id,
        brand_id=brand.id,
        brand_name=brand.name,
        website=brand.website,
        region=project.default_region,
        language=project.default_language,
        status=project.status,
        data_source="live_web_research",
        latest_run=None,
    )


@router.get("/projects")
async def list_projects(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(GEOProject, Brand)
        .join(Brand, Brand.id == GEOProject.brand_id)
        .order_by(GEOProject.updated_at.desc())
    )
    items = []
    for project, brand in result.all():
        latest_result = await db.execute(
            select(AnalysisRun)
            .where(AnalysisRun.project_id == project.id)
            .order_by(AnalysisRun.version.desc())
            .limit(1)
        )
        latest = latest_result.scalar_one_or_none()
        items.append(
            ProjectSummaryResponse(
                id=project.id,
                brand_id=brand.id,
                brand_name=brand.name,
                website=brand.website,
                region=project.default_region,
                language=project.default_language,
                status=project.status,
                data_source="live_web_research",
                latest_run=await _run_response(db, latest) if latest else None,
            )
        )
    return {"items": items}


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse)
async def get_project(project_id: int, db: AsyncSession = Depends(get_db)):
    project, brand = await _project_or_404(db, project_id)
    result = await db.execute(
        select(AnalysisRun)
        .where(AnalysisRun.project_id == project.id)
        .order_by(AnalysisRun.version.desc())
    )
    runs = [await _run_response(db, item) for item in result.scalars().all()]
    return ProjectDetailResponse(
        id=project.id,
        brand_id=brand.id,
        brand_name=brand.name,
        website=brand.website,
        region=project.default_region,
        language=project.default_language,
        status=project.status,
        data_source="live_web_research",
        latest_run=runs[0] if runs else None,
        runs=runs,
        settings=json.loads(project.settings_json),
    )


@router.patch("/projects/{project_id}", response_model=ProjectDetailResponse)
async def update_project(
    project_id: int,
    data: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
):
    project, brand = await _project_or_404(db, project_id)
    provided = data.model_dump(exclude_unset=True)
    if "website" in provided:
        brand.website = data.website
    if "region" in provided:
        project.default_region = data.region
        brand.target_regions = data.region
    if data.language is not None:
        project.default_language = data.language
    if "industry" in provided:
        brand.industry = data.industry
    if data.target_users is not None:
        brand.target_users = "；".join(data.target_users)
    settings = json.loads(project.settings_json)
    for key in ("competitors", "source_scope", "platforms", "repetitions", "target_users", "industry"):
        if key in provided:
            settings[key] = provided[key]
    project.settings_json = json.dumps(settings, ensure_ascii=False)
    await db.commit()
    return await get_project(project_id, db)


@router.post(
    "/projects/{project_id}/runs/impact-preview",
    response_model=IncrementalImpactResponse,
)
async def preview_incremental_impact(
    project_id: int,
    data: IncrementalImpactPreview,
    db: AsyncSession = Depends(get_db),
):
    await _project_or_404(db, project_id)
    parent = await db.get(AnalysisRun, data.parent_run_id)
    if parent is None or parent.project_id != project_id:
        raise HTTPException(status_code=422, detail="父运行不属于当前项目")
    impact = analyze_incremental_impact(json.loads(parent.input_snapshot), data.input_snapshot)
    affected = list(impact.affected_stages)
    reusable = [key for key in STAGE_KEYS if key not in affected]
    return IncrementalImpactResponse(
        affected_stages=affected,
        reusable_stages=reusable,
        reasons=list(impact.reasons),
    )


@router.post("/runs/{run_id}/assets", response_model=AnalysisRunResponse)
async def link_run_assets(
    run_id: int,
    data: RunAssetLinkCreate,
    db: AsyncSession = Depends(get_db),
):
    run = await _run_or_404(db, run_id)
    _ensure_run_mutable(run)
    project, _ = await _project_or_404(db, run.project_id)
    stages = await _stages_by_key(db, run.id)
    sources = set(json.loads(run.data_sources))

    if data.research_run_id is not None:
        research = await db.get(ResearchRunV1, data.research_run_id)
        if research is None or research.brand_id != project.brand_id:
            raise HTTPException(status_code=422, detail="研究资产不属于当前项目品牌")
        if research.status not in {"completed", "partial"}:
            raise HTTPException(status_code=409, detail="研究资产尚未形成可审阅结果，不能推进阶段")
        research.analysis_run_id = run.id
        _complete_stage(stages["scope_confirmation"], [f"project:{project.id}"])
        if research.status == "completed":
            _complete_stage(stages["public_research"], [f"research_run:{research.id}"])
            _complete_stage(stages["research_synthesis"], [f"research_run:{research.id}"])
        else:
            for key in ("public_research", "research_synthesis"):
                stages[key].status = "partial"
                stages[key].progress = 50
                stages[key].reason = "research_gate_not_met"
                stages[key].output_refs = json.dumps([f"research_run:{research.id}"], ensure_ascii=False)
        research_scope = json.loads(research.scope_json)
        sources.add(research_scope.get("acquisition_source", "public_web_research"))

    if data.prompt_set_id is not None:
        prompt_set = await db.get(PromptSetV1, data.prompt_set_id)
        if prompt_set is None or prompt_set.brand_id != project.brand_id:
            raise HTTPException(status_code=422, detail="Prompt 资产不属于当前项目品牌")
        prompt_set.analysis_run_id = run.id
        _complete_stage(stages["prompt_planning"], [f"prompt_set:{prompt_set.id}"])

    if data.experiment_id is not None:
        experiment = await db.get(ExperimentV1, data.experiment_id)
        if experiment is None or experiment.brand_id != project.brand_id:
            raise HTTPException(status_code=422, detail="采样资产不属于当前项目品牌")
        if experiment.valid_samples <= 0:
            raise HTTPException(status_code=409, detail="采样资产没有有效样本，不能推进阶段")
        experiment.analysis_run_id = run.id
        experiment.sample_role = "exploration" if run.run_type == "reconnaissance" else "formal_baseline"
        sampling = stages["ai_sampling"]
        sampling.status = "partial" if experiment.failed_samples else "completed"
        sampling.progress = round(experiment.valid_samples / max(experiment.planned_samples, 1) * 100)
        sampling.reason = "存在失败样本，未计入有效指标" if experiment.failed_samples else None
        sampling.output_refs = json.dumps([f"experiment:{experiment.id}"], ensure_ascii=False)
        sources.add(experiment.data_source)

    if data.report_id is not None:
        report = await db.get(InsightReportV1, data.report_id)
        if report is None or report.brand_id != project.brand_id:
            raise HTTPException(status_code=422, detail="报告资产不属于当前项目品牌")
        report.analysis_run_id = run.id
        _complete_stage(stages["diagnosis"], [f"insight_report:{report.id}"])
        _complete_stage(stages["opportunity_planning"], [f"insight_report:{report.id}"])

    run.data_sources = json.dumps(sorted(sources), ensure_ascii=False)
    run.status = "running"
    run.started_at = run.started_at or datetime.now(UTC).replace(tzinfo=None)
    next_stage = next((item for item in sorted(stages.values(), key=lambda item: item.position) if item.status == "pending"), None)
    run.current_stage = next_stage.stage_key if next_stage else None
    await db.commit()
    await db.refresh(run)
    return await _run_response(db, run)


@router.post("/runs/{run_id}/research-import")
async def import_run_research(
    run_id: int,
    data: ResearchSnapshotImport,
    db: AsyncSession = Depends(get_db),
):
    run = await _run_or_404(db, run_id)
    _ensure_run_mutable(run)
    project, brand = await _project_or_404(db, run.project_id)
    if not brand.website:
        raise HTTPException(status_code=422, detail="导入真实研究前必须补充品牌官网以确认实体")
    scope = {**data.scope, "acquisition_source": data.acquisition_source}
    spec = ResearchSnapshotSpec(
        name=data.name,
        version=data.version,
        brand_input=BrandInput(
            name=brand.name,
            aliases=json.loads(brand.aliases or "[]"),
            website=brand.website,
            market=project.default_region or brand.target_regions or "未指定市场",
            language=project.default_language,
            products=data.products,
            personas=data.personas,
            goals=data.goals,
        ),
        sources=tuple(
            ResearchSourceSpec(
                source_key=item.source_key,
                source_type=item.source_type,
                source_tier=item.source_tier,
                url=item.url,
                title=item.title,
                publisher=item.publisher,
                status=item.status,
                evidence_excerpt=item.evidence_excerpt,
                captured_at=item.captured_at.replace(tzinfo=None),
            )
            for item in data.sources
        ),
        facts=tuple(
            ResearchFactSpec(
                fact_key=item.fact_key,
                category=item.category,
                subject=item.subject,
                predicate=item.predicate,
                value=item.value,
                source_ids=tuple(item.source_ids),
                evidence_summary=item.evidence_summary,
                status=item.status,
                confidence=item.confidence,
                valid_at=item.valid_at.replace(tzinfo=None) if item.valid_at else None,
            )
            for item in data.facts
        ),
        demand_signals=tuple(
            DemandSignalSpec(
                signal_key=item.signal_key,
                channel=item.channel,
                theme=item.theme,
                user_language=item.user_language,
                evidence_excerpt=item.evidence_excerpt,
                source_key=item.source_key,
                strength=item.strength,
                status=item.status,
            )
            for item in data.demand_signals
        ),
        competitors=tuple(
            CompetitorEvidenceSpec(
                competitor_name=item.competitor_name,
                origin=item.origin,
                relationship=item.relationship,
                review_status=item.review_status,
                evidence_source_ids=tuple(item.evidence_source_ids),
                rationale=item.rationale,
            )
            for item in data.competitors
        ),
        gaps=tuple(data.gaps),
        scope=scope,
    )
    research, prompt_set, created = await persist_research_snapshot(db, brand, spec)
    prompt_count = (
        await db.execute(
            select(func.count(PromptItemV1.id)).where(PromptItemV1.prompt_set_id == prompt_set.id)
        )
    ).scalar_one()
    gate = compute_research_gate(
        reachable_sources=sum(item.status == "reachable" for item in data.sources),
        source_tiers={item.source_tier for item in data.sources if item.status == "reachable"},
        approved_facts=sum(item.status == "approved" for item in data.facts),
        confirmed_demand_signals=sum(item.status == "confirmed" for item in data.demand_signals),
        confirmed_competitors=sum(item.review_status == "confirmed" for item in data.competitors),
        candidate_prompts=prompt_count,
        sourced_prompts=prompt_count,
        prompt_set_status=prompt_set.status,
    )
    research.status = "completed" if gate["research_complete"] else "partial"
    await db.commit()
    linked_run = await link_run_assets(
        run_id,
        RunAssetLinkCreate(research_run_id=research.id, prompt_set_id=prompt_set.id),
        db,
    )
    return {
        "created": created,
        "research_run_id": research.id,
        "prompt_set_id": prompt_set.id,
        "data_source": data.acquisition_source,
        "research_gate": gate,
        "run": linked_run,
    }


@router.post("/runs/{run_id}/prepare")
async def prepare_reconnaissance_run(
    run_id: int,
    db: AsyncSession = Depends(get_db),
):
    run = await _run_or_404(db, run_id)
    _ensure_run_mutable(run)
    project, brand = await _project_or_404(db, run.project_id)
    if run.run_type != "reconnaissance":
        raise HTTPException(status_code=409, detail="只有快速摸底运行可以执行引导式准备")
    settings = json.loads(project.settings_json)
    prompts = build_exploration_prompts(
        brand.name,
        industry=settings.get("industry") or brand.industry,
    )
    await ensure_platform_catalog(db)
    connector_result = await db.execute(
        select(PlatformConnector).where(PlatformConnector.connector_type == "native_search")
    )
    requested = set(settings.get("platforms") or [])
    candidates = []
    for connector in connector_result.scalars().all():
        if requested and connector.name not in requested:
            continue
        metadata = json.loads(connector.capabilities or "{}")
        candidates.append(
            {
                "name": connector.name,
                "status": connector.status,
                "authorized": connector.status == "ready",
                "preflight": "passed" if connector.status == "ready" else connector.status,
                "weight": metadata.get("default_weight", 0),
            }
        )
    platform = select_exploration_platform(candidates)
    snapshot = json.loads(run.input_snapshot)
    snapshot.update(
        {
            "exploration_prompts": prompts,
            "selected_platform": platform.name if platform else None,
            "platform_selection_reason": platform.reason
            if platform
            else "没有同时满足授权和预检通过条件的平台，采样保持等待。",
        }
    )
    run.input_snapshot = json.dumps(snapshot, ensure_ascii=False)
    run.status = "running"
    run.current_stage = "public_research"
    run.started_at = run.started_at or datetime.now(UTC).replace(tzinfo=None)
    stages = await _stages_by_key(db, run.id)
    _complete_stage(stages["scope_confirmation"], [f"project:{project.id}"])
    await db.commit()
    await db.refresh(run)
    return {
        "exploration_prompts": prompts,
        "selected_platform": platform.name if platform else None,
        "platform_selection_reason": snapshot["platform_selection_reason"],
        "run": await _run_response(db, run),
    }


@router.post(
    "/projects/{project_id}/runs",
    response_model=AnalysisRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_run(project_id: int, data: AnalysisRunCreate, db: AsyncSession = Depends(get_db)):
    await _project_or_404(db, project_id)
    if data.run_type == "incremental" and data.parent_run_id is None:
        raise HTTPException(status_code=422, detail="增量运行必须指定父运行")
    parent = None
    if data.parent_run_id is not None:
        parent = await db.get(AnalysisRun, data.parent_run_id)
        if parent is None or parent.project_id != project_id:
            raise HTTPException(status_code=422, detail="父运行不属于当前项目")
    version_result = await db.execute(
        select(func.coalesce(func.max(AnalysisRun.version), 0)).where(AnalysisRun.project_id == project_id)
    )
    version = int(version_result.scalar_one()) + 1
    input_snapshot = json.loads(parent.input_snapshot) if parent else {}
    input_snapshot.update(data.input_snapshot)
    run = AnalysisRun(
        project_id=project_id,
        parent_run_id=data.parent_run_id,
        version=version,
        run_type=data.run_type,
        input_snapshot=json.dumps(input_snapshot, ensure_ascii=False),
        data_sources=parent.data_sources if parent else json.dumps(["live_web_research"], ensure_ascii=False),
    )
    db.add(run)
    await db.flush()
    child_stages: dict[str, AnalysisStage] = {}
    for position, stage_key in enumerate(STAGE_KEYS, start=1):
        stage = AnalysisStage(
                analysis_run_id=run.id,
                stage_key=stage_key,
                position=position,
                idempotency_key=f"run:{run.id}:stage:{stage_key}",
        )
        db.add(stage)
        child_stages[stage_key] = stage
    if data.run_type == "incremental" and parent is not None:
        parent_stages = await _stages_by_key(db, parent.id)
        impact = analyze_incremental_impact(json.loads(parent.input_snapshot), input_snapshot)
        affected = set(impact.affected_stages)
        reason = "；".join(impact.reasons) or "输入未变化"
        for stage_key in STAGE_KEYS:
            parent_stage = parent_stages[stage_key]
            child_stage = child_stages[stage_key]
            if stage_key in affected:
                decision = "invalidated"
                decision_reason = reason
            elif parent_stage.status in {"completed", "skipped"}:
                decision = "reused"
                decision_reason = f"{stage_key} 的输入未受本次配置变化影响"
                child_stage.status = "skipped"
                child_stage.progress = 100
                child_stage.reason = "reused_from_parent"
                child_stage.input_refs = parent_stage.input_refs
                child_stage.output_refs = parent_stage.output_refs
                child_stage.completed_at = datetime.now(UTC).replace(tzinfo=None)
            else:
                decision = "unavailable"
                decision_reason = f"父版本 {stage_key} 没有可复用的完成资产"
            db.add(
                EvidenceReuse(
                    analysis_run_id=run.id,
                    source_run_id=parent.id,
                    evidence_type="stage",
                    evidence_key=stage_key,
                    decision=decision,
                    reason=decision_reason,
                )
            )
    await db.commit()
    await db.refresh(run)
    return await _run_response(db, run)


@router.get("/runs/{run_id}/reuse")
async def get_run_reuse(run_id: int, db: AsyncSession = Depends(get_db)):
    await _run_or_404(db, run_id)
    result = await db.execute(
        select(EvidenceReuse)
        .where(EvidenceReuse.analysis_run_id == run_id)
        .order_by(EvidenceReuse.id)
    )
    return {
        "items": [
            {
                "evidence_type": item.evidence_type,
                "evidence_key": item.evidence_key,
                "decision": item.decision,
                "reason": item.reason,
                "source_run_id": item.source_run_id,
                "freshness_checked_at": item.freshness_checked_at.replace(tzinfo=UTC)
                if item.freshness_checked_at.tzinfo is None
                else item.freshness_checked_at,
            }
            for item in result.scalars().all()
        ]
    }


@router.post("/runs/{run_id}/stages/{stage_key}/checkpoint")
async def create_checkpoint(
    run_id: int,
    stage_key: str,
    data: CheckpointCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    run = await _run_or_404(db, run_id)
    _ensure_run_mutable(run)
    result = await db.execute(
        select(AnalysisStage).where(
            AnalysisStage.analysis_run_id == run_id,
            AnalysisStage.stage_key == stage_key,
        )
    )
    stage = result.scalar_one_or_none()
    if stage is None:
        raise HTTPException(status_code=404, detail="运行阶段不存在")
    request_id = request.headers.get("x-request-id")
    checkpoint = checkpoint_for_stage(stage_key=stage_key, reason=data.reason, request_id=request_id)
    stage.status = "waiting_for_user"
    stage.reason = data.reason
    stage.request_id = request_id
    await db.commit()
    return {
        "stage_key": stage.stage_key,
        "status": stage.status,
        "reason": stage.reason,
        "request_id": stage.request_id,
        "checkpoint": {
            "action": checkpoint.action,
            "can_auto_resume": checkpoint.can_auto_resume,
        },
    }


@router.post("/runs/{run_id}/stages/{stage_key}/resume")
async def resume_stage(
    run_id: int,
    stage_key: str,
    data: StageResumeCreate,
    db: AsyncSession = Depends(get_db),
):
    run = await _run_or_404(db, run_id)
    _ensure_run_mutable(run)
    result = await db.execute(
        select(AnalysisStage).where(
            AnalysisStage.analysis_run_id == run_id,
            AnalysisStage.stage_key == stage_key,
        )
    )
    stage = result.scalar_one_or_none()
    if stage is None:
        raise HTTPException(status_code=404, detail="运行阶段不存在")
    if stage.status not in {"waiting_for_user", "blocked", "failed"}:
        raise HTTPException(status_code=409, detail="当前阶段不处于可恢复状态")
    expected = {
        "challenge_required": "challenge_resolved",
        "authorization_required": "authorization_completed",
        "review_required": "review_completed",
    }.get(stage.reason)
    if expected != data.resolution:
        raise HTTPException(status_code=422, detail="恢复动作与等待原因不匹配")
    stage.status = "running"
    stage.reason = None
    stage.started_at = stage.started_at or datetime.now(UTC).replace(tzinfo=None)
    run.status = "running"
    run.current_stage = stage.stage_key
    await db.commit()
    return {"stage_key": stage.stage_key, "status": stage.status, "reason": stage.reason}


@router.post("/runs/{run_id}/review", response_model=AnalysisRunResponse)
async def review_run_report(
    run_id: int,
    data: ReportReviewCreate,
    db: AsyncSession = Depends(get_db),
):
    run = await _run_or_404(db, run_id)
    _ensure_run_mutable(run)
    stages = await _stages_by_key(db, run_id)
    if stages["diagnosis"].status not in {"completed", "skipped"}:
        raise HTTPException(status_code=409, detail="诊断尚未完成，不能审核报告")
    review = stages["report_review"]
    if data.approved:
        _complete_stage(review, stages["diagnosis"].output_refs and json.loads(stages["diagnosis"].output_refs) or [])
        run.status = "completed"
        run.current_stage = None
        run.completed_at = datetime.now(UTC).replace(tzinfo=None)
    else:
        review.status = "waiting_for_user"
        review.reason = "review_required"
        run.status = "waiting_for_user"
        run.current_stage = "report_review"
    review.input_refs = json.dumps([f"review_note:{data.note or 'none'}"], ensure_ascii=False)
    await db.commit()
    await db.refresh(run)
    return await _run_response(db, run)
