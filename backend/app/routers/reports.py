from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import GEOReport, ScoreHistory, Brand
from app.schemas.task import ReportResponse, ScoreHistoryResponse
import json as json_mod

router = APIRouter(prefix="/api/reports", tags=["报告"])


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(report_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(GEOReport).where(GEOReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")

    platform_comparison = None
    if report.platform_comparison:
        try:
            platform_comparison = json_mod.loads(report.platform_comparison)
        except Exception:
            pass

    competitor_analysis = None
    if report.competitor_analysis:
        try:
            competitor_analysis = json_mod.loads(report.competitor_analysis)
        except Exception:
            pass

    recommendations = None
    if report.recommendations:
        try:
            recommendations = json_mod.loads(report.recommendations)
        except Exception:
            pass

    return ReportResponse(
        id=report.id,
        task_id=report.task_id,
        brand_id=report.brand_id,
        overall_score=report.overall_score,
        brand_hit_rate=report.brand_hit_rate,
        avg_position_score=report.avg_position_score,
        sentiment_score=report.sentiment_score,
        competitor_pressure_score=report.competitor_pressure_score,
        coverage_stability_score=report.coverage_stability_score,
        total_questions=report.total_questions,
        total_platforms=report.total_platforms,
        brand_hit_count=report.brand_hit_count,
        brand_miss_count=report.brand_miss_count,
        positive_count=report.positive_count,
        neutral_count=report.neutral_count,
        negative_count=report.negative_count,
        avg_brand_position=report.avg_brand_position,
        platform_comparison=platform_comparison,
        competitor_analysis=competitor_analysis,
        summary=report.summary,
        recommendations=recommendations,
        created_at=report.created_at,
    )


@router.get("/brand/{brand_id}/history", response_model=list[ScoreHistoryResponse])
async def get_brand_history(brand_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ScoreHistory)
        .where(ScoreHistory.brand_id == brand_id)
        .order_by(ScoreHistory.detected_at.desc())
        .limit(30)
    )
    history = result.scalars().all()
    return [
        ScoreHistoryResponse(
            id=h.id,
            brand_id=h.brand_id,
            overall_score=h.overall_score,
            brand_hit_rate=h.brand_hit_rate,
            detected_at=h.detected_at,
        )
        for h in history
    ]
