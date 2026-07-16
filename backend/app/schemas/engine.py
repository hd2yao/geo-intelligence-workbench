from datetime import datetime
from pydantic import BaseModel, Field


class AIEngineBase(BaseModel):
    name: str = Field(..., max_length=100)
    provider: str = Field(default="volcengine")
    base_url: str = Field(...)
    api_key: str = Field(...)
    model_id: str = Field(...)
    purpose: str = Field(default="detection")  # detection|analysis
    max_tokens: int = Field(default=2048)
    temperature: float = Field(default=0.7)
    is_active: bool = True


class AIEngineCreate(AIEngineBase):
    pass


class AIEngineUpdate(BaseModel):
    name: str | None = None
    api_key: str | None = None
    model_id: str | None = None
    purpose: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    is_active: bool | None = None


class AIEngineResponse(AIEngineBase):
    id: int
    created_at: datetime
    # 不返回 api_key 的完整内容，只显示后4位
    api_key_masked: str | None = None

    class Config:
        from_attributes = True


class AIEngineTestResponse(BaseModel):
    success: bool
    message: str
    model: str | None = None
    latency_ms: int | None = None
