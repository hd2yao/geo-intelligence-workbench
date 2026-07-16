from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def _capture(repetition: int, answer: str) -> dict:
    return {
        "sample_key": f"q01-r{repetition:02d}",
        "prompt_key": "q01",
        "prompt": "豪华新能源 SUV 怎么选？",
        "platform": "DeepSeek",
        "data_source": "manual_import",
        "repetition": repetition,
        "status": "valid",
        "raw_answer": f"{answer.rstrip('。')}-\n1。",
        "search_requested": True,
        "search_observed": True,
        "citations": [
            {
                "title": "蔚来 ES6 车型说明",
                "url": "https://www.nio.example/es6?utm_source=deepseek",
                "visible_snippet": "蔚来 ES6 起售价 33.8 万元并支持换电服务。",
                "order": 1,
            }
        ],
    }


def test_diagnose_api_returns_full_evidence_chain_and_six_layer_report() -> None:
    request = {
        "brand": {
            "name": "蔚来",
            "aliases": ["NIO"],
            "website": "https://www.nio.cn",
            "market": "中国大陆",
            "language": "zh-CN",
        },
        "competitors": [
            {
                "name": "问界",
                "origin": "observed",
                "relationship": "direct",
                "review_status": "confirmed",
            }
        ],
        "captures": [
            _capture(1, "1. 问界：增程补能便利。\n2. 蔚来 ES6：售价 33.8 万元，支持换电。"),
            _capture(2, "1. 问界：适合家庭用户。"),
            _capture(3, "1. 问界：价格更低。\n4. 蔚来 ES6：售价 33.8 万元，支持换电。"),
        ],
        "source_documents": [
            {
                "page_id": "page-nio-es6",
                "url": "https://www.nio.example/es6",
                "canonical_url": "https://www.nio.example/es6",
                "domain": "nio.example",
                "publisher": "蔚来",
                "title": "蔚来 ES6 车型说明",
                "source_type": "official",
                "brand_owned": True,
                "authority_tier": "primary",
                "access_status": "reachable",
                "evidence_scope": "full_text",
                "content_text": "蔚来 ES6 起售价为 33.8 万元，并支持换电服务。",
                "fetch_method": "manual_import",
            }
        ],
        "retest_repetitions": 5,
    }

    with TestClient(app) as client:
        response = client.post("/api/v1/core/diagnose", json=request)

    assert response.status_code == 200
    result = response.json()
    assert {
        "observations",
        "source_documents",
        "claims",
        "assessments",
        "source_influence",
        "issues",
        "opportunities",
        "report",
        "markdown",
    } <= set(result)
    assert result["report"]["source_summary"]["citation_occurrence_count"] == 3
    assert result["report"]["source_summary"]["unique_url_count"] == 1
    assert len(result["report"]["layer_summaries"]) == 6
    assert len(result["report"]["prompt_summaries"]) == 1
    prompt_summary = result["report"]["prompt_summaries"][0]
    assert prompt_summary["brand_mention_rate"] == 66.67
    assert prompt_summary["brand_first_mention_top3_rate"] == 66.67
    assert prompt_summary["brand_explicit_top3_rate"] == 33.33
    assert prompt_summary["citation_occurrence_count"] == 3
    assert result["report"]["full_text_source_count"] == 1
    assert result["report"]["snippet_only_source_count"] == 0
    assert result["report"]["claim_link_rate"] > 0
    assert result["report"]["competitor_summaries"][0]["name"] == "问界"
    assert {item["layer"] for item in result["report"]["layer_summaries"]} == {
        "visibility",
        "factuality",
        "evidence",
        "stability",
        "competition",
        "governance_attribution",
    }
    assert result["report"]["review_queue_count"] == len(result["assessments"])
    assert result["assessments"]
    assert all(item["linkage_method"] == "explicit_marker" for item in result["assessments"])
    assert all(item["review_status"] == "pending_review" for item in result["assessments"])
    assert "声明级引用支持" in result["markdown"]
    assert "逐问题诊断" in result["markdown"]
    assert "竞品可见性对比" in result["markdown"]
    assert "信源类型结构" in result["markdown"]
    assert "观察事实与推断分开" in result["markdown"]


def test_diagnose_api_reports_no_data_instead_of_crashing_when_all_samples_fail() -> None:
    request = {
        "brand": {
            "name": "测试品牌",
            "aliases": [],
            "website": "https://brand.example",
            "market": "中国大陆",
            "language": "zh-CN",
        },
        "competitors": [
            {
                "name": "竞品甲",
                "origin": "observed",
                "relationship": "direct",
                "review_status": "pending",
            }
        ],
        "captures": [
            {
                "sample_key": "q01-r01",
                "prompt_key": "q01",
                "prompt": "测试品牌值得买吗？",
                "platform": "DeepSeek",
                "data_source": "browser_native",
                "repetition": 1,
                "status": "auth_required",
                "raw_answer": "",
                "search_requested": True,
                "search_observed": False,
                "citations": [],
            }
        ],
        "source_documents": [],
        "retest_repetitions": 5,
    }

    with TestClient(app) as client:
        response = client.post("/api/v1/core/diagnose", json=request)

    assert response.status_code == 200
    result = response.json()
    assert result["report"]["valid_sample_count"] == 0
    assert result["report"]["brand_mention_rate"] is None
    assert result["report"]["competitor_summaries"][0]["top3_gap_vs_brand_pp"] is None
    assert "无数据" in result["markdown"]
    assert "None%" not in result["markdown"]
