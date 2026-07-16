from datetime import datetime
from pydantic import BaseModel, Field


class QuestionGroupBase(BaseModel):
    name: str = Field(..., max_length=200)
    description: str | None = None


class QuestionGroupCreate(QuestionGroupBase):
    brand_id: int


class QuestionGroupUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class QuestionGroupResponse(QuestionGroupBase):
    id: int
    brand_id: int
    created_at: datetime
    question_count: int | None = None

    class Config:
        from_attributes = True


class QuestionBase(BaseModel):
    text: str = Field(..., max_length=1000)
    intent_type: str = Field(default="recommendation")
    priority: int = Field(default=5, ge=1, le=10)
    is_active: bool = True
    verified_stable: bool = False


class QuestionCreate(QuestionBase):
    group_id: int


class QuestionUpdate(BaseModel):
    text: str | None = None
    intent_type: str | None = None
    priority: int | None = None
    is_active: bool | None = None
    verified_stable: bool | None = None


class QuestionResponse(QuestionBase):
    id: int
    group_id: int
    created_at: datetime

    class Config:
        from_attributes = True
