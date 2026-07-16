from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import asyncio
import json

from app.database import get_db
from app.models import CheckTask, CheckResult, Brand, QuestionGroup, GEOReport, AIEngine, AnalysisResult
from app.schemas.task import TaskCreate, TaskResponse, TaskDetailResponse, ReportResponse
from app.services.providers.volcengine import VolcEngineProvider
from app.services.task_executor import TaskExecutor
from app.services.report_gen import generate_markdown_report
from app.config import settings

router = APIRouter(prefix="/api/tasks", tags=["检测任务"])


def _task_to_response(task: CheckTask, brand_name: str = None, group_name: str = None) -> TaskDetailResponse:
    progress = 0.0
    if task.total_questions > 0:
        progress = task.completed_questions / task.total_questions * 100

    report_id = None
    if task.geo_report:
        report_id = task.geo_report.id

    return TaskDetailResponse(
        id=task.id,
        brand_id=task.brand_id,
        question_group_id=task.question_group_id,
        status=task.status,
        total_questions=task.total_questions,
        completed_questions=task.completed_questions,
        total_platforms=task.total_platforms,
        estimated_cost=task.estimated_cost,
        started_at=task.started_at,
        completed_at=task.completed_at,
        created_at=task.created_at,
        brand_name=brand_name,
        group_name=group_name,
        progress_percent=round(progress, 1),
        report_id=report_id,
    )


@router.get("", response_model=list[TaskDetailResponse])
async def list_tasks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(CheckTask)
        .options(
            selectinload(CheckTask.brand),
            selectinload(CheckTask.geo_report),
        )
        .order_by(CheckTask.created_at.desc())
    )
    tasks = result.scalars().all()
    responses = []
    for task in tasks:
        brand_name = task.brand.name if task.brand else None
        responses.append(_task_to_response(task, brand_name=brand_name))
    return responses


@router.post("", response_model=TaskResponse)
async def create_task(
    data: TaskCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    # 验证品牌存在
    brand_result = await db.execute(select(Brand).where(Brand.id == data.brand_id))
    if not brand_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="品牌不存在")

    # 验证问题分组存在
    group_result = await db.execute(
        select(QuestionGroup).where(QuestionGroup.id == data.question_group_id)
    )
    if not group_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="问题分组不存在")

    # 验证平台存在
    if data.engine_ids:
        engines_result = await db.execute(
            select(AIEngine).where(AIEngine.id.in_(data.engine_ids))
        )
        engines = engines_result.scalars().all()
        if len(engines) != len(data.engine_ids):
            raise HTTPException(status_code=400, detail="部分平台不存在")

    # 计算预估费用
    from app.models import Question
    q_result = await db.execute(
        select(Question).where(
            Question.group_id == data.question_group_id,
            Question.is_active == True,
        )
    )
    questions = list(q_result.scalars().all())
    if data.max_questions:
        questions = questions[:data.max_questions]
    num_questions = len(questions)
    num_platforms = len(data.engine_ids) if data.engine_ids else 1
    # 简单估算：每个问题 500 token，每个结果分析 800 token，约 0.003 元/问题
    estimated_cost = num_questions * num_platforms * 0.003

    task = CheckTask(
        brand_id=data.brand_id,
        question_group_id=data.question_group_id,
        status="pending",
        estimated_cost=estimated_cost,
        engine_ids=json.dumps(data.engine_ids or [], ensure_ascii=False),
        max_questions=data.max_questions,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # 后台执行检测
    background_tasks.add_task(run_task_background, task.id)

    return TaskResponse(
        id=task.id,
        brand_id=task.brand_id,
        question_group_id=task.question_group_id,
        status=task.status,
        total_questions=task.total_questions,
        completed_questions=task.completed_questions,
        total_platforms=task.total_platforms,
        estimated_cost=task.estimated_cost,
        started_at=task.started_at,
        completed_at=task.completed_at,
        created_at=task.created_at,
    )


async def run_task_background(task_id: int):
    """后台执行检测任务"""
    from app.main import get_db_session
    provider = VolcEngineProvider(
        api_key=settings.volcengine_api_key,
        base_url=settings.volcengine_base_url,
    )
    async for db in get_db_session():
        try:
            executor = TaskExecutor(db, provider)
            await executor.execute(task_id)
        except Exception as e:
            print(f"Task {task_id} failed: {e}")
        finally:
            break


@router.get("/{task_id}", response_model=TaskDetailResponse)
async def get_task(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(CheckTask)
        .options(
            selectinload(CheckTask.brand),
            selectinload(CheckTask.geo_report),
        )
        .where(CheckTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    brand_name = task.brand.name if task.brand else None
    return _task_to_response(task, brand_name=brand_name)


@router.get("/{task_id}/results")
async def get_task_results(task_id: int, db: AsyncSession = Depends(get_db)):
    """获取任务下的所有检测结果"""
    result = await db.execute(
        select(CheckResult)
        .options(
            selectinload(CheckResult.analysis),
        )
        .where(CheckResult.task_id == task_id)
        .order_by(CheckResult.created_at)
    )
    results = result.scalars().all()

    # 加载问题文本和平台名称
    from app.models import Question, AIEngine
    output = []
    for r in results:
        q_result = await db.execute(select(Question.text).where(Question.id == r.question_id))
        q_text = q_result.scalar_one_or_none() or ""
        e_result = await db.execute(select(AIEngine.name).where(AIEngine.id == r.engine_id))
        e_name = e_result.scalar_one_or_none() or ""

        analysis_data = None
        if r.analysis:
            import json as json_mod
            competitor_mentions = None
            if r.analysis.competitor_mentions:
                try:
                    competitor_mentions = json_mod.loads(r.analysis.competitor_mentions)
                except Exception:
                    competitor_mentions = {}

            analysis_data = {
                "brand_mentioned": bool(r.analysis.brand_mentioned) if r.analysis.brand_mentioned is not None else None,
                "brand_mentions": r.analysis.brand_mentions,
                "brand_alias_hit": r.analysis.brand_alias_hit,
                "brand_position": r.analysis.brand_position,
                "brand_position_ratio": r.analysis.brand_position_ratio,
                "competitor_mentions": competitor_mentions,
                "sentiment": r.analysis.sentiment,
                "sentiment_score": r.analysis.sentiment_score,
                "is_recommended": bool(r.analysis.is_recommended) if r.analysis.is_recommended is not None else None,
                "recommendation_strength": r.analysis.recommendation_strength,
                "answer_summary": r.analysis.answer_summary,
                "improvement_suggestion": r.analysis.improvement_suggestion,
                "missing_topics": r.analysis.missing_topics,
                "reason": r.analysis.reason,
                "created_at": r.analysis.created_at.isoformat() if r.analysis.created_at else None,
            }

        output.append({
            "id": r.id,
            "task_id": r.task_id,
            "question_id": r.question_id,
            "question_text": q_text,
            "engine_id": r.engine_id,
            "engine_name": e_name,
            "raw_answer": r.raw_answer,
            "model_version": r.model_version,
            "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens,
            "total_tokens": r.total_tokens,
            "latency_ms": r.latency_ms,
            "error_message": r.error_message,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "analysis": analysis_data,
        })

    return output


@router.get("/{task_id}/report", response_model=ReportResponse)
async def get_task_report(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(GEOReport).where(GEOReport.task_id == task_id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")

    import json as json_mod
    platform_comparison = None
    if report.platform_comparison:
        try:
            platform_comparison = json_mod.loads(report.platform_comparison)
        except Exception:
            platform_comparison = {}

    competitor_analysis = None
    if report.competitor_analysis:
        try:
            competitor_analysis = json_mod.loads(report.competitor_analysis)
        except Exception:
            competitor_analysis = {}

    recommendations = None
    if report.recommendations:
        try:
            recommendations = json_mod.loads(report.recommendations)
        except Exception:
            recommendations = []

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


@router.get("/{task_id}/report/export")
async def export_report(task_id: int, db: AsyncSession = Depends(get_db)):
    """导出报告为 Markdown"""
    # 加载报告
    report_result = await db.execute(
        select(GEOReport).where(GEOReport.task_id == task_id)
    )
    report = report_result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")

    # 加载任务和品牌
    task_result = await db.execute(
        select(CheckTask).options(selectinload(CheckTask.brand)).where(CheckTask.id == task_id)
    )
    task = task_result.scalar_one()
    brand = task.brand

    # 加载检测结果
    results_result = await db.execute(
        select(CheckResult)
        .options(selectinload(CheckResult.analysis))
        .where(CheckResult.task_id == task_id)
    )
    results = list(results_result.scalars().all())

    # 加载问题文本
    from app.models import Question, AIEngine
    import json as json_mod

    all_items = []
    hit_items = []
    miss_items = []

    for r in results:
        q_result = await db.execute(select(Question.text).where(Question.id == r.question_id))
        q_text = q_result.scalar_one_or_none() or ""
        e_result = await db.execute(select(AIEngine.name).where(AIEngine.id == r.engine_id))
        e_name = e_result.scalar_one_or_none() or ""

        item = {
            "question": q_text,
            "platform": e_name,
            "raw_answer": r.raw_answer,
            "brand_mentioned": r.analysis.brand_mentioned if r.analysis else None,
            "brand_mentions": r.analysis.brand_mentions if r.analysis else 0,
            "brand_position": r.analysis.brand_position if r.analysis else "未分析",
            "sentiment": r.analysis.sentiment if r.analysis else "未分析",
            "recommendation_strength": r.analysis.recommendation_strength if r.analysis else "未分析",
            "answer_summary": r.analysis.answer_summary if r.analysis else "",
            "reason": r.analysis.reason if r.analysis else "",
            "improvement_suggestion": r.analysis.improvement_suggestion if r.analysis else "",
        }
        all_items.append(item)

        if r.analysis and r.analysis.brand_mentioned:
            hit_items.append(item)
        else:
            miss_items.append(item)

    # 生成建议
    recommendations = []
    for item in miss_items[:5]:
        recommendations.append({
            "priority": "高",
            "content": f"问题「{item['question'][:30]}...」：{item['improvement_suggestion'] or '品牌未出现，建议增加相关内容'}"
        })

    import json as json_mod
    competitor_analysis = {}
    if report.competitor_analysis:
        try:
            competitor_analysis = json_mod.loads(report.competitor_analysis)
        except Exception:
            pass

    competitor_pressure = "无" if not competitor_analysis else f"有{len(competitor_analysis)}个竞品出现"

    md = generate_markdown_report(
        brand_name=brand.name,
        detected_at=report.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        platform_name="豆包",
        total_questions=report.total_questions or 0,
        overall_score=report.overall_score or 0,
        grade="B+",
        brand_hit_rate=report.brand_hit_rate or 0,
        brand_hit_count=report.brand_hit_count or 0,
        recommendation_rate=(report.positive_count or 0) / max(report.total_questions or 1, 1),
        positive_rate=(report.positive_count or 0) / max(report.total_questions or 1, 1),
        avg_position=report.avg_brand_position or "未出现",
        competitor_pressure=competitor_pressure,
        score_breakdown={
            "brand": round((report.brand_hit_rate or 0) * 40),
            "position": round((report.avg_position_score or 0)),
            "sentiment": round((report.sentiment_score or 0)),
            "competitor": round((report.competitor_pressure_score or 0)),
            "stability": round((report.coverage_stability_score or 0)),
        },
        hit_items=hit_items,
        miss_items=miss_items,
        recommendations=recommendations,
        all_items=all_items,
    )

    return StreamingResponse(
        iter([md]),
        media_type="text/markdown",
        headers={
            "Content-Disposition": f"attachment; filename=geo-report-{task_id}.md"
        },
    )


@router.delete("/{task_id}")
async def delete_task(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CheckTask).where(CheckTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    await db.delete(task)
    await db.commit()
    return {"message": "删除成功"}
