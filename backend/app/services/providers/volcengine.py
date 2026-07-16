import httpx
from dataclasses import asdict

from app.services.providers.base import BaseAIProvider, AIResponse


class VolcEngineProvider(BaseAIProvider):
    """火山引擎统一 Provider
    共用同一个 API Key，通过不同的 model_id 区分：
    - 豆包模型：用于检测（回答用户问题）
    - DeepSeek 模型：用于分析（二次分析）
    """

    def __init__(self, api_key: str, base_url: str = "https://ark.cn-beijing.volces.com/api/v3"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    async def ask(
        self,
        question: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AIResponse:
        """调用火山引擎 OpenAI 兼容接口"""
        import time
        start_time = time.time()

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": question}],
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                )

                elapsed_ms = int((time.time() - start_time) * 1000)

                if response.status_code != 200:
                    error_text = response.text
                    return AIResponse(
                        answer="",
                        model=model,
                        prompt_tokens=0,
                        completion_tokens=0,
                        total_tokens=0,
                        latency_ms=elapsed_ms,
                        error=f"HTTP {response.status_code}: {error_text[:500]}",
                    )

                data = response.json()

                # 解析响应
                content = data["choices"][0]["message"]["content"]
                usage = data.get("usage", {})
                model_used = data.get("model", model)

                return AIResponse(
                    answer=content,
                    model=model_used,
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    total_tokens=usage.get("total_tokens", 0),
                    latency_ms=elapsed_ms,
                    error=None,
                )

        except httpx.TimeoutException:
            elapsed_ms = int((time.time() - start_time) * 1000)
            return AIResponse(
                answer="",
                model=model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=elapsed_ms,
                error="请求超时（60秒）",
            )
        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            return AIResponse(
                answer="",
                model=model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=elapsed_ms,
                error=str(e),
            )
