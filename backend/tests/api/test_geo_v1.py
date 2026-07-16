from fastapi.testclient import TestClient
from concurrent.futures import ThreadPoolExecutor

from app.main import app


def test_demo_bootstrap_exposes_complete_geo_workflow() -> None:
    with TestClient(app) as client:
        bootstrap = client.post("/api/v1/demo/bootstrap")

        assert bootstrap.status_code == 201
        payload = bootstrap.json()
        assert payload["data_source"] == "demo"
        assert payload["brand_id"] > 0
        assert payload["experiment_id"] > 0

        overview = client.get("/api/v1/overview")
        workspace = client.get(f"/api/v1/brands/{payload['brand_id']}/workspace")
        prompts = client.get(f"/api/v1/brands/{payload['brand_id']}/prompts")
        report = client.get(
            f"/api/v1/experiments/{payload['experiment_id']}/report"
        )
        recommendations = client.get(
            f"/api/v1/brands/{payload['brand_id']}/recommendations"
        )

    assert overview.status_code == 200
    assert overview.json()["quality"]["valid_samples"] == 48
    assert overview.json()["quality"]["planned_samples"] == 54
    assert workspace.status_code == 200
    assert len(workspace.json()["competitors"]) == 3
    assert len(workspace.json()["authority_sources"]) >= 3
    assert prompts.status_code == 200
    assert len(prompts.json()["items"]) == 9
    assert report.status_code == 200
    report_payload = report.json()
    assert report_payload["measurement_contract"]["data_source"] == "demo"
    assert report_payload["funnel"]["answer_coverage"] == 100.0
    assert len(report_payload["platforms"]) == 3
    assert len(report_payload["competitors"]) == 4
    assert len(report_payload["evidence"]) >= 12
    assert recommendations.status_code == 200
    assert len(recommendations.json()["items"]) >= 6


def test_demo_bootstrap_is_idempotent() -> None:
    with TestClient(app) as client:
        first = client.post("/api/v1/demo/bootstrap")
        second = client.post("/api/v1/demo/bootstrap")

    assert first.status_code in {200, 201}
    assert second.status_code == 200
    assert first.json()["brand_id"] == second.json()["brand_id"]
    assert second.json()["created"] is False


def test_every_response_has_request_id() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["x-request-id"]


def test_connector_uses_secret_reference_without_exposing_secret_value() -> None:
    with TestClient(app) as client:
        client.post("/api/v1/demo/bootstrap")
        connectors = client.get("/api/v1/connectors")
        openai = next(
            item for item in connectors.json()["items"] if item["name"] == "OpenAI API"
        )
        invalid = client.put(
            f"/api/v1/connectors/{openai['id']}/secret-ref",
            json={"secret_ref": "plain-secret-value"},
        )
        valid = client.put(
            f"/api/v1/connectors/{openai['id']}/secret-ref",
            json={"secret_ref": "env:OPENAI_API_KEY"},
        )

    assert connectors.status_code == 200
    assert "api_key" not in openai
    assert invalid.status_code == 422
    assert valid.status_code == 200
    assert valid.json()["secret_ref"] == "env:OPENAI_API_KEY"


def test_recommendation_status_can_be_updated() -> None:
    with TestClient(app) as client:
        bootstrap = client.post("/api/v1/demo/bootstrap").json()
        recommendations = client.get(
            f"/api/v1/brands/{bootstrap['brand_id']}/recommendations"
        ).json()["items"]
        updated = client.patch(
            f"/api/v1/recommendations/{recommendations[0]['id']}",
            json={"status": "in_progress"},
        )

    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"


def test_demo_bootstrap_is_safe_under_concurrent_requests() -> None:
    with TestClient(app) as client:
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(
                pool.map(lambda _: client.post("/api/v1/demo/bootstrap"), range(4))
            )
        brands = client.get("/api/brands").json()

    assert all(response.status_code in {200, 201} for response in responses)
    assert sum(brand["name"] == "清流 GEO" for brand in brands) == 1


def test_platform_catalog_covers_domestic_and_global_ai_search_surfaces() -> None:
    with TestClient(app) as client:
        client.post("/api/v1/demo/bootstrap")
        response = client.get("/api/v1/connectors")

    assert response.status_code == 200
    payload = response.json()
    products = {item["name"]: item for item in payload["items"]}
    assert payload["summary"]["domestic"] >= 6
    assert payload["summary"]["global"] >= 4
    assert {
        "DeepSeek",
        "豆包",
        "通义千问",
        "腾讯元宝",
        "百度文心一言",
        "Kimi",
        "ChatGPT Search",
        "Gemini",
        "Perplexity",
        "Claude",
    }.issubset(products)
    assert products["ChatGPT Search"]["market"] == "global"
    assert products["ChatGPT Search"]["default_weight"] == 100
    assert products["DeepSeek"]["surface"] == "consumer_search"
    assert products["DeepSeek"]["capabilities"]["citations"] is True
    assert products["豆包"]["status"] == "awaiting_authorization"
    assert all(
        item["status"] != "demo_ready"
        for item in payload["items"]
        if item["market"] in {"domestic", "global"}
    )


def test_nio_reference_case_is_imported_with_source_contract_and_20_samples() -> None:
    with TestClient(app) as client:
        response = client.post("/api/v1/reference-cases/nio/bootstrap")
        payload = response.json()
        projects = client.get("/api/v1/projects")
        overview = client.get(
            "/api/v1/overview", params={"brand_id": payload["brand_id"]}
        )
        report = client.get(
            f"/api/v1/experiments/{payload['experiment_id']}/report"
        )

    assert response.status_code in {200, 201}
    assert payload["data_source"] == "reference_import"
    assert payload["source"]["repository"] == "yaojingang/yao-geo-skills"
    assert payload["source"]["license"] == "MIT"
    assert projects.status_code == 200
    assert {item["brand_name"] for item in projects.json()["items"]} >= {
        "清流 GEO",
        "蔚来",
    }
    nio_project = next(
        item for item in projects.json()["items"] if item["brand_name"] == "蔚来"
    )
    assert nio_project["prompt_count"] == 4
    assert overview.status_code == 200
    assert overview.json()["brand"]["name"] == "蔚来"
    assert overview.json()["quality"]["valid_samples"] == 20
    assert overview.json()["metrics"][0]["value"] == 95.0
    assert report.status_code == 200
    report_payload = report.json()
    assert report_payload["measurement_contract"]["data_source"] == "reference_import"
    assert report_payload["measurement_contract"]["prompt_count"] == 4
    assert report_payload["measurement_contract"]["repetitions"] == 5
    assert report_payload["measurement_contract"]["source_repository"] == "yaojingang/yao-geo-skills"
    assert report_payload["measurement_contract"]["source_case_date"] == "2026-06-20"
    assert report_payload["funnel"]["brand_mention"] == 95.0
    assert len(report_payload["evidence"]) == 20
    assert all(item["platform"] == "DeepSeek" for item in report_payload["evidence"])
    assert all(
        item["data_source"] == "reference_import"
        for item in report_payload["evidence"]
    )


def test_nio_research_case_exposes_real_source_ledgers_before_ai_sampling() -> None:
    with TestClient(app) as client:
        response = client.post("/api/v1/research-cases/nio/bootstrap")
        payload = response.json()
        workspace = client.get(f"/api/v1/brands/{payload['brand_id']}/workspace")
        prompts = client.get(f"/api/v1/brands/{payload['brand_id']}/prompts")

    assert response.status_code in {200, 201}
    assert payload["data_source"] == "public_web_research"

    workspace_payload = workspace.json()
    assert workspace_payload["research_run"]["status"] == "completed"
    assert workspace_payload["research_gate"]["research_complete"] is True
    assert workspace_payload["research_gate"]["ai_sampling_allowed"] is False
    assert len(workspace_payload["sources"]) >= 10
    assert len(workspace_payload["facts"]) >= 15
    assert len(workspace_payload["demand_signals"]) >= 6
    assert len(workspace_payload["competitor_evidence"]) >= 6
    assert {item["source_tier"] for item in workspace_payload["sources"]} >= {
        "official",
        "authoritative",
        "media",
        "community",
    }
    assert all(item["source_ids"] for item in workspace_payload["facts"])
    assert any(item["status"] == "restricted" for item in workspace_payload["sources"])

    prompt_payload = prompts.json()
    assert prompt_payload["prompt_set"]["status"] == "candidate"
    assert prompt_payload["quality"]["candidate_count"] >= 24
    assert prompt_payload["quality"]["baseline_count"] == 12
    assert prompt_payload["quality"]["unsourced_count"] == 0
    assert all(item["provenance"]["source_ids"] for item in prompt_payload["items"])
