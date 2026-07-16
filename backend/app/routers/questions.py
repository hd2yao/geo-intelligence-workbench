from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models import QuestionGroup, Question
from app.schemas.question import (
    QuestionGroupCreate, QuestionGroupUpdate, QuestionGroupResponse,
    QuestionCreate, QuestionUpdate, QuestionResponse,
)

router = APIRouter(prefix="/api", tags=["问题管理"])


@router.get("/groups", response_model=list[QuestionGroupResponse])
async def list_groups(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(QuestionGroup, func.count(Question.id).label("question_count"))
        .outerjoin(Question, Question.group_id == QuestionGroup.id)
        .group_by(QuestionGroup.id)
        .order_by(QuestionGroup.created_at.desc())
    )
    rows = result.all()
    return [
        QuestionGroupResponse(
            id=grp.id,
            name=grp.name,
            description=grp.description,
            brand_id=grp.brand_id,
            created_at=grp.created_at,
            question_count=count,
        )
        for grp, count in rows
    ]


@router.post("/groups", response_model=QuestionGroupResponse)
async def create_group(data: QuestionGroupCreate, db: AsyncSession = Depends(get_db)):
    group = QuestionGroup(
        name=data.name,
        description=data.description,
        brand_id=data.brand_id,
    )
    db.add(group)
    await db.commit()
    await db.refresh(group)
    return QuestionGroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        brand_id=group.brand_id,
        created_at=group.created_at,
        question_count=0,
    )


@router.put("/groups/{group_id}", response_model=QuestionGroupResponse)
async def update_group(
    group_id: int,
    data: QuestionGroupUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(QuestionGroup).where(QuestionGroup.id == group_id))
    group = result.scalar_one_or_none()
    if not group:
        raise HTTPException(status_code=404, detail="分组不存在")

    if data.name is not None:
        group.name = data.name
    if data.description is not None:
        group.description = data.description

    await db.commit()
    await db.refresh(group)

    count_result = await db.execute(
        select(func.count(Question.id)).where(Question.group_id == group_id)
    )
    count = count_result.scalar() or 0

    return QuestionGroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        brand_id=group.brand_id,
        created_at=group.created_at,
        question_count=count,
    )


@router.delete("/groups/{group_id}")
async def delete_group(group_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(QuestionGroup).where(QuestionGroup.id == group_id))
    group = result.scalar_one_or_none()
    if not group:
        raise HTTPException(status_code=404, detail="分组不存在")
    await db.delete(group)
    await db.commit()
    return {"message": "删除成功"}


@router.get("/groups/{group_id}/questions", response_model=list[QuestionResponse])
async def list_questions(group_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Question)
        .where(Question.group_id == group_id)
        .order_by(Question.priority.desc(), Question.created_at.desc())
    )
    questions = result.scalars().all()
    return [
        QuestionResponse(
            id=q.id,
            text=q.text,
            intent_type=q.intent_type,
            priority=q.priority,
            is_active=q.is_active,
            verified_stable=q.verified_stable,
            group_id=q.group_id,
            created_at=q.created_at,
        )
        for q in questions
    ]


@router.post("/questions", response_model=list[QuestionResponse])
async def create_questions(
    items: list[QuestionCreate],
    db: AsyncSession = Depends(get_db),
):
    """批量创建问题"""
    created = []
    for data in items:
        q = Question(
            text=data.text,
            intent_type=data.intent_type,
            priority=data.priority,
            is_active=data.is_active,
            verified_stable=data.verified_stable,
            group_id=data.group_id,
        )
        db.add(q)
        created.append(q)
    await db.commit()
    for q in created:
        await db.refresh(q)
    return [
        QuestionResponse(
            id=q.id,
            text=q.text,
            intent_type=q.intent_type,
            priority=q.priority,
            is_active=q.is_active,
            verified_stable=q.verified_stable,
            group_id=q.group_id,
            created_at=q.created_at,
        )
        for q in created
    ]


@router.put("/questions/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: int,
    data: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Question).where(Question.id == question_id))
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="问题不存在")

    if data.text is not None:
        q.text = data.text
    if data.intent_type is not None:
        q.intent_type = data.intent_type
    if data.priority is not None:
        q.priority = data.priority
    if data.is_active is not None:
        q.is_active = data.is_active
    if data.verified_stable is not None:
        q.verified_stable = data.verified_stable

    await db.commit()
    await db.refresh(q)
    return QuestionResponse(
        id=q.id,
        text=q.text,
        intent_type=q.intent_type,
        priority=q.priority,
        is_active=q.is_active,
        verified_stable=q.verified_stable,
        group_id=q.group_id,
        created_at=q.created_at,
    )


@router.delete("/questions/{question_id}")
async def delete_question(question_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Question).where(Question.id == question_id))
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="问题不存在")
    await db.delete(q)
    await db.commit()
    return {"message": "删除成功"}
