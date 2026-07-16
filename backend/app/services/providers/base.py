from dataclasses import dataclass
from typing import Protocol


@dataclass
class AIResponse:
    """统一响应格式"""
    answer: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int
    error: str | None


class BaseAIProvider(Protocol):
    """AI Provider 抽象接口"""

    async def ask(
        self,
        question: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AIResponse:
        """发送问题，返回 AI 回答"""
        ...
