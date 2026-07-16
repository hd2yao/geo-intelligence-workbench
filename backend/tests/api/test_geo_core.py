import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


FIXTURE = Path(__file__).parents[1] / "fixtures" / "geo_core" / "unseen_brand.json"


def test_core_plan_generates_research_review_and_baseline_prompts() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload.update(
        {
            "facts": [
                {
                    "subject": payload["brand"]["name"],
                    "predicate": "产品",
                    "value": product,
                    "source_ids": ["src-own-001"],
                    "status": "approved",
                    "confidence": 0.9,
                }
                for product in payload["brand"]["products"]
            ],
            "competitors": [
                {
                    "name": "净水品牌A",
                    "origin": "seeded",
                    "relationship": "direct",
                    "review_status": "confirmed",
                }
            ],
            "baseline_limit": 12,
        }
    )

    with TestClient(app) as client:
        response = client.post("/api/v1/core/plan", json=payload)

    assert response.status_code == 200
    result = response.json()
    assert len(result["prompt_candidates"]) >= 24
    assert len(result["baseline_prompts"]) == 12
    assert len({item["intent"] for item in result["baseline_prompts"]}) >= 6
    assert result["confirmed_competitors"][0]["name"] == "净水品牌A"


def test_core_analyze_returns_recomputed_report_instead_of_seeded_numbers() -> None:
    request = {
        "brand": {
            "name": "测试品牌",
            "website": "https://example.com",
            "market": "中国大陆",
            "language": "zh-CN",
        },
        "competitors": [],
        "captures": [
            {
                "sample_key": "sample-1",
                "prompt_key": "prompt-1",
                "prompt": "推荐一个品牌",
                "platform": "DeepSeek",
                "data_source": "manual_import",
                "repetition": 1,
                "status": "valid",
                "raw_answer": "1. 竞品A\n4. 测试品牌",
                "search_requested": True,
                "search_observed": True,
                "citations": []
            }
        ],
        "demand_validated": True,
        "retest_repetitions": 3
    }

    with TestClient(app) as client:
        response = client.post("/api/v1/core/analyze", json=request)

    assert response.status_code == 200
    result = response.json()
    assert result["report"]["measurement_contract"]["planned_samples"] == 1
    metric_map = {item["metric_key"]: item for item in result["metrics"]}
    assert metric_map["brand_mention_rate"]["value"] == 100.0
    assert result["report"]["evidence_index"]["sample-1"]["status"] == "valid"


def test_core_retest_contract_locks_prompts_platforms_and_repetitions() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/core/retest-contract",
            json={
                "prompt_keys": ["prompt-2", "prompt-1", "prompt-2"],
                "platforms": ["豆包", "DeepSeek", "豆包"],
                "repetitions": 3,
            },
        )

    assert response.status_code == 200
    assert response.json() == {
        "prompt_keys": ["prompt-1", "prompt-2"],
        "platforms": ["DeepSeek", "豆包"],
        "repetitions": 3,
        "comparison_mode": "locked_baseline",
    }


def test_core_demand_assessment_requires_independent_confirmed_sources() -> None:
    request = {
        "prompt_keys": ["prompt-1", "prompt-2"],
        "signals": [
            {
                "signal_id": "search-1",
                "prompt_key": "prompt-1",
                "source_type": "search_result",
                "source_ref": "https://example.com/search",
                "observed_text": "存在搜索结果",
                "status": "confirmed",
                "strength": 3,
            },
            {
                "signal_id": "support-1",
                "prompt_key": "prompt-1",
                "source_type": "customer_support",
                "source_ref": "ticket-set",
                "observed_text": "客服重复收到该问题",
                "status": "confirmed",
                "strength": 4,
            },
        ],
    }

    with TestClient(app) as client:
        response = client.post("/api/v1/core/demand-assess", json=request)

    assert response.status_code == 200
    assessments = {item["prompt_key"]: item for item in response.json()["assessments"]}
    assert assessments["prompt-1"]["status"] == "validated"
    assert assessments["prompt-1"]["can_create_content_opportunity"] is True
    assert assessments["prompt-2"]["status"] == "no_evidence"
