from datetime import datetime
from pydantic import BaseModel, Field


class BrandBase(BaseModel):
    name: str = Field(..., max_length=200)
    aliases: list[str] | None = None
    website: str | None = None
    industry: str | None = None
    description: str | None = None
    selling_points: str | None = None
    target_users: str | None = None
    target_regions: str | None = None
    keywords: list[str] | None = None
    authority_links: list[str] | None = None
    ambiguity_notes: str | None = None


class BrandCreate(BrandBase):
    pass


class BrandUpdate(BaseModel):
    name: str | None = None
    aliases: list[str] | None = None
    website: str | None = None
    industry: str | None = None
    description: str | None = None
    selling_points: str | None = None
    target_users: str | None = None
    target_regions: str | None = None
    keywords: list[str] | None = None
    authority_links: list[str] | None = None
    ambiguity_notes: str | None = None


class BrandResponse(BrandBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Competitor
class CompetitorBase(BaseModel):
    name: str = Field(..., max_length=200)
    aliases: list[str] | None = None
    website: str | None = None
    description: str | None = None


class CompetitorCreate(CompetitorBase):
    brand_id: int


class CompetitorUpdate(BaseModel):
    name: str | None = None
    aliases: list[str] | None = None
    website: str | None = None
    description: str | None = None


class CompetitorResponse(CompetitorBase):
    id: int
    brand_id: int
    created_at: datetime

    class Config:
        from_attributes = True
