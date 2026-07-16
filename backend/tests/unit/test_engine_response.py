from datetime import datetime

from app.models.engine import AIEngine
from app.routers.engines import _engine_to_response


def test_engine_response_masks_api_key() -> None:
    engine = AIEngine(
        id=1,
        name="测试平台",
        provider="volcengine",
        base_url="https://example.invalid/api",
        api_key="not-a-real-secret-1234",
        model_id="test-model",
        purpose="detection",
        max_tokens=128,
        temperature=0.0,
        is_active=True,
        created_at=datetime(2026, 7, 14),
    )

    response = _engine_to_response(engine)

    assert response.api_key == ""
    assert response.api_key_masked == "***1234"
    assert "not-a-real-secret" not in response.model_dump_json()

