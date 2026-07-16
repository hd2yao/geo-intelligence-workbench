from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import asyncio

from app.database import get_db
from app.models import AIEngine
from app.schemas.engine import (
    AIEngineCreate, AIEngineUpdate, AIEngineResponse, AIEngineTestResponse,
)
from app.services.providers.volcengine import VolcEngineProvider
from app.config import settings

router = APIRouter(prefix="/api/engines", tags=["AI平台配置"])


def _engine_to_response(engine: AIEngine) -> AIEngineResponse:
    # 只返回 API Key 的后4位
    masked = None
    if engine.api_key and len(engine.api_key) > 4:
        masked = "***" + engine.api_key[-4:]
    return AIEngineResponse(
        id=engine.id,
        name=engine.name,
        provider=engine.provider,
        base_url=engine.base_url,
        api_key="",
        api_key_masked=masked,
        model_id=engine.model_id,
        purpose=engine.purpose,
        max_tokens=engine.max_tokens,
        temperature=engine.temperature,
        is_active=engine.is_active,
        created_at=engine.created_at,
    )


@router.get("", response_model=list[AIEngineResponse])
async def list_engines(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AIEngine).order_by(AIEngine.created_at.desc()))
    engines = result.scalars().all()
    return [_engine_to_response(e) for e in engines]


@router.post("", response_model=AIEngineResponse)
async def create_engine(data: AIEngineCreate, db: AsyncSession = Depends(get_db)):
    engine = AIEngine(
        name=data.name,
        provider=data.provider,
        base_url=data.base_url,
        api_key=data.api_key,
        model_id=data.model_id,
        purpose=data.purpose,
        max_tokens=data.max_tokens,
        temperature=data.temperature,
        is_active=data.is_active,
    )
    db.add(engine)
    await db.commit()
    await db.refresh(engine)
    return _engine_to_response(engine)


@router.put("/{engine_id}", response_model=AIEngineResponse)
async def update_engine(
    engine_id: int,
    data: AIEngineUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(AIEngine).where(AIEngine.id == engine_id))
    engine = result.scalar_one_or_none()
    if not engine:
        raise HTTPException(status_code=404, detail="平台不存在")

    if data.name is not None:
        engine.name = data.name
    if data.api_key is not None:
        engine.api_key = data.api_key
    if data.model_id is not None:
        engine.model_id = data.model_id
    if data.purpose is not None:
        engine.purpose = data.purpose
    if data.max_tokens is not None:
        engine.max_tokens = data.max_tokens
    if data.temperature is not None:
        engine.temperature = data.temperature
    if data.is_active is not None:
        engine.is_active = data.is_active

    await db.commit()
    await db.refresh(engine)
    return _engine_to_response(engine)


@router.delete("/{engine_id}")
async def delete_engine(engine_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AIEngine).where(AIEngine.id == engine_id))
    engine = result.scalar_one_or_none()
    if not engine:
        raise HTTPException(status_code=404, detail="平台不存在")
    await db.delete(engine)
    await db.commit()
    return {"message": "删除成功"}


@router.post("/{engine_id}/test", response_model=AIEngineTestResponse)
async def test_engine(engine_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AIEngine).where(AIEngine.id == engine_id))
    engine = result.scalar_one_or_none()
    if not engine:
        raise HTTPException(status_code=404, detail="平台不存在")

    provider = VolcEngineProvider(api_key=engine.api_key, base_url=engine.base_url)

    try:
        response = await provider.ask(
            question="你好，请简单介绍一下你自己。",
            model=engine.model_id,
            temperature=0.7,
            max_tokens=100,
        )

        if response.error:
            return AIEngineTestResponse(
                success=False,
                message=f"调用失败：{response.error}",
                latency_ms=response.latency_ms,
            )

        return AIEngineTestResponse(
            success=True,
            message="调用成功",
            model=response.model,
            latency_ms=response.latency_ms,
        )

    except Exception as e:
        return AIEngineTestResponse(
            success=False,
            message=f"异常：{str(e)}",
        )
