import json
from datetime import UTC
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import AnalysisRun, AnalysisStage, Brand, GEOProject
from app.schemas.workbench import (
    AnalysisRunCreate,
    AnalysisRunResponse,
    CheckpointCreate,
    IncrementalImpactPreview,
    IncrementalImpactResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectSummaryResponse,
    StageResponse,
)
from app.services.workbench.checkpoints import checkpoint_for_stage
from app.services.workbench.impact_analysis import analyze_incremental_impact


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
    brand = Brand(name=data.brand_name, website=data.website, target_regions=data.region)
    db.add(brand)
    await db.flush()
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
    )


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


@router.post(
    "/projects/{project_id}/runs",
    response_model=AnalysisRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_run(project_id: int, data: AnalysisRunCreate, db: AsyncSession = Depends(get_db)):
    await _project_or_404(db, project_id)
    if data.run_type == "incremental" and data.parent_run_id is None:
        raise HTTPException(status_code=422, detail="增量运行必须指定父运行")
    if data.parent_run_id is not None:
        parent = await db.get(AnalysisRun, data.parent_run_id)
        if parent is None or parent.project_id != project_id:
            raise HTTPException(status_code=422, detail="父运行不属于当前项目")
    version_result = await db.execute(
        select(func.coalesce(func.max(AnalysisRun.version), 0)).where(AnalysisRun.project_id == project_id)
    )
    version = int(version_result.scalar_one()) + 1
    run = AnalysisRun(
        project_id=project_id,
        parent_run_id=data.parent_run_id,
        version=version,
        run_type=data.run_type,
        input_snapshot=json.dumps(data.input_snapshot, ensure_ascii=False),
        data_sources=json.dumps(["live_web_research"], ensure_ascii=False),
    )
    db.add(run)
    await db.flush()
    for position, stage_key in enumerate(STAGE_KEYS, start=1):
        db.add(
            AnalysisStage(
                analysis_run_id=run.id,
                stage_key=stage_key,
                position=position,
                idempotency_key=f"run:{run.id}:stage:{stage_key}",
            )
        )
    await db.commit()
    await db.refresh(run)
    return await _run_response(db, run)


@router.post("/runs/{run_id}/stages/{stage_key}/checkpoint")
async def create_checkpoint(
    run_id: int,
    stage_key: str,
    data: CheckpointCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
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
