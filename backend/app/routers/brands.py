from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import json

from app.database import get_db
from app.models import Brand, Competitor
from app.schemas.brand import (
    BrandCreate, BrandUpdate, BrandResponse,
    CompetitorCreate, CompetitorUpdate, CompetitorResponse,
)

router = APIRouter(prefix="/api/brands", tags=["品牌"])


def _brand_to_response(brand: Brand) -> BrandResponse:
    data = {
        "id": brand.id,
        "name": brand.name,
        "aliases": brand.get_aliases_list(),
        "website": brand.website,
        "industry": brand.industry,
        "description": brand.description,
        "selling_points": brand.selling_points,
        "target_users": brand.target_users,
        "target_regions": brand.target_regions,
        "keywords": brand.get_keywords_list(),
        "authority_links": brand.get_authority_links_list(),
        "ambiguity_notes": brand.ambiguity_notes,
        "created_at": brand.created_at,
        "updated_at": brand.updated_at,
    }
    return BrandResponse(**data)


def _competitor_to_response(comp: Competitor) -> CompetitorResponse:
    return CompetitorResponse(
        id=comp.id,
        name=comp.name,
        aliases=comp.get_aliases_list(),
        website=comp.website,
        description=comp.description,
        brand_id=comp.brand_id,
        created_at=comp.created_at,
    )


@router.get("", response_model=list[BrandResponse])
async def list_brands(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Brand).order_by(Brand.created_at.desc()))
    brands = result.scalars().all()
    return [_brand_to_response(b) for b in brands]


@router.post("", response_model=BrandResponse)
async def create_brand(data: BrandCreate, db: AsyncSession = Depends(get_db)):
    brand = Brand(
        name=data.name,
        aliases=json.dumps(data.aliases or [], ensure_ascii=False),
        website=data.website,
        industry=data.industry,
        description=data.description,
        selling_points=data.selling_points,
        target_users=data.target_users,
        target_regions=data.target_regions,
        keywords=json.dumps(data.keywords or [], ensure_ascii=False),
        authority_links=json.dumps(data.authority_links or [], ensure_ascii=False),
        ambiguity_notes=data.ambiguity_notes,
    )
    db.add(brand)
    await db.commit()
    await db.refresh(brand)
    return _brand_to_response(brand)


@router.get("/{brand_id}", response_model=BrandResponse)
async def get_brand(brand_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Brand).options(selectinload(Brand.competitors)).where(Brand.id == brand_id)
    )
    brand = result.scalar_one_or_none()
    if not brand:
        raise HTTPException(status_code=404, detail="品牌不存在")
    return _brand_to_response(brand)


@router.put("/{brand_id}", response_model=BrandResponse)
async def update_brand(brand_id: int, data: BrandUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Brand).where(Brand.id == brand_id))
    brand = result.scalar_one_or_none()
    if not brand:
        raise HTTPException(status_code=404, detail="品牌不存在")

    if data.name is not None:
        brand.name = data.name
    if data.aliases is not None:
        brand.aliases = json.dumps(data.aliases, ensure_ascii=False)
    if data.website is not None:
        brand.website = data.website
    if data.industry is not None:
        brand.industry = data.industry
    if data.description is not None:
        brand.description = data.description
    if data.selling_points is not None:
        brand.selling_points = data.selling_points
    if data.target_users is not None:
        brand.target_users = data.target_users
    if data.target_regions is not None:
        brand.target_regions = data.target_regions
    if data.keywords is not None:
        brand.keywords = json.dumps(data.keywords, ensure_ascii=False)
    if data.authority_links is not None:
        brand.authority_links = json.dumps(data.authority_links, ensure_ascii=False)
    if data.ambiguity_notes is not None:
        brand.ambiguity_notes = data.ambiguity_notes

    brand.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(brand)
    return _brand_to_response(brand)


@router.delete("/{brand_id}")
async def delete_brand(brand_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Brand).where(Brand.id == brand_id))
    brand = result.scalar_one_or_none()
    if not brand:
        raise HTTPException(status_code=404, detail="品牌不存在")
    await db.delete(brand)
    await db.commit()
    return {"message": "删除成功"}


# 竞品管理
@router.get("/{brand_id}/competitors", response_model=list[CompetitorResponse])
async def list_competitors(brand_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Competitor).where(Competitor.brand_id == brand_id)
    )
    comps = result.scalars().all()
    return [_competitor_to_response(c) for c in comps]


@router.post("/{brand_id}/competitors", response_model=CompetitorResponse)
async def create_competitor(
    brand_id: int,
    data: CompetitorCreate,
    db: AsyncSession = Depends(get_db),
):
    if data.brand_id != brand_id:
        raise HTTPException(status_code=400, detail="品牌ID不匹配")

    comp = Competitor(
        name=data.name,
        aliases=json.dumps(data.aliases or [], ensure_ascii=False),
        website=data.website,
        description=data.description,
        brand_id=brand_id,
    )
    db.add(comp)
    await db.commit()
    await db.refresh(comp)
    return _competitor_to_response(comp)


@router.put("/{brand_id}/competitors/{comp_id}", response_model=CompetitorResponse)
async def update_competitor(
    brand_id: int,
    comp_id: int,
    data: CompetitorUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Competitor).where(Competitor.id == comp_id, Competitor.brand_id == brand_id)
    )
    comp = result.scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="竞品不存在")

    if data.name is not None:
        comp.name = data.name
    if data.aliases is not None:
        comp.aliases = json.dumps(data.aliases, ensure_ascii=False)
    if data.website is not None:
        comp.website = data.website
    if data.description is not None:
        comp.description = data.description

    await db.commit()
    await db.refresh(comp)
    return _competitor_to_response(comp)


@router.delete("/{brand_id}/competitors/{comp_id}")
async def delete_competitor(
    brand_id: int,
    comp_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Competitor).where(Competitor.id == comp_id, Competitor.brand_id == brand_id)
    )
    comp = result.scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="竞品不存在")
    await db.delete(comp)
    await db.commit()
    return {"message": "删除成功"}
