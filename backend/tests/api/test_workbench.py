from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def _create_project(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/workbench/projects",
        json={"brand_name": f"测试品牌-{uuid4().hex[:8]}", "website": "https://example.com"},
    )
    assert response.status_code == 201
    return response.json()


def test_minimum_project_creation_does_not_bootstrap_demo_data() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        detail = client.get(f"/api/v1/workbench/projects/{project['id']}")

    assert project["brand_name"].startswith("测试品牌-")
    assert project["website"] == "https://example.com"
    assert project["data_source"] == "live_web_research"
    assert project["latest_run"] is None
    assert detail.status_code == 200
    assert detail.json()["runs"] == []


def test_project_list_only_returns_explicit_workbench_projects() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        response = client.get("/api/v1/workbench/projects")

    assert response.status_code == 200
    items = response.json()["items"]
    assert any(item["id"] == project["id"] for item in items)
    assert all(item["data_source"] == "live_web_research" for item in items)


def test_reconnaissance_run_is_versioned_and_initializes_stages() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        response = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "reconnaissance", "input_snapshot": {"goal": "快速摸底"}},
        )

    assert response.status_code == 201
    run = response.json()
    assert run["version"] == 1
    assert run["status"] == "pending"
    assert run["input_snapshot"] == {"goal": "快速摸底"}
    assert [stage["stage_key"] for stage in run["stages"]] == [
        "scope_confirmation",
        "public_research",
        "research_synthesis",
        "prompt_planning",
        "ai_sampling",
        "diagnosis",
        "opportunity_planning",
        "report_review",
    ]


def test_incremental_run_requires_parent_from_same_project() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        response = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "incremental"},
        )

    assert response.status_code == 422


def test_incremental_preview_explains_rerun_and_reuse_scope() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        parent = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={
                "run_type": "reconnaissance",
                "input_snapshot": {"region": "中国大陆", "platforms": ["deepseek"]},
            },
        ).json()
        response = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs/impact-preview",
            json={
                "parent_run_id": parent["id"],
                "input_snapshot": {"region": "中国大陆", "platforms": ["doubao"]},
            },
        )

    assert response.status_code == 200
    preview = response.json()
    assert preview["affected_stages"][0] == "ai_sampling"
    assert "prompt_planning" in preview["reusable_stages"]
    assert preview["reasons"]


def test_platform_challenge_checkpoint_pauses_sampling_stage() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        run = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "reconnaissance"},
        ).json()
        response = client.post(
            f"/api/v1/workbench/runs/{run['id']}/stages/ai_sampling/checkpoint",
            json={"reason": "challenge_required"},
            headers={"x-request-id": "challenge-test"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "waiting_for_user"
    assert response.json()["checkpoint"]["action"] == "resolve_platform_challenge"
    assert response.json()["request_id"] == "challenge-test"


def test_reference_case_is_labeled_and_exposes_real_audit_progress() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/workbench/cases/nio-reference")

    assert response.status_code == 200
    case = response.json()
    assert case["data_source"] == "reference_import"
    assert case["is_current_live_result"] is False
    assert case["metrics"]["research_sources"] == 19
    assert case["metrics"]["valid_samples"] == 20
    assert case["metrics"]["claims"] == 775
    assert case["completeness"]["full_source_bodies"] == 0
    assert case["report_markdown"].startswith("# ")


def test_real_research_assets_advance_run_without_faking_sampling() -> None:
    with TestClient(app) as client:
        project = client.post(
            "/api/v1/workbench/projects",
            json={"brand_name": "蔚来", "website": "https://www.nio.cn/"},
        ).json()
        run = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "reconnaissance"},
        ).json()
        assets = client.post("/api/v1/research-cases/nio/bootstrap").json()
        response = client.post(
            f"/api/v1/workbench/runs/{run['id']}/assets",
            json={
                "research_run_id": assets["research_run_id"],
                "prompt_set_id": assets["prompt_set_id"],
            },
        )

    assert response.status_code == 200
    linked = response.json()
    by_key = {stage["stage_key"]: stage for stage in linked["stages"]}
    assert by_key["scope_confirmation"]["status"] == "completed"
    assert by_key["public_research"]["status"] == "completed"
    assert by_key["research_synthesis"]["status"] == "completed"
    assert by_key["prompt_planning"]["status"] == "completed"
    assert by_key["ai_sampling"]["status"] == "pending"
    assert by_key["public_research"]["output_refs"] == [
        f"research_run:{assets['research_run_id']}"
    ]


def test_incremental_run_persists_reused_and_invalidated_stage_decisions() -> None:
    with TestClient(app) as client:
        existing = client.get("/api/v1/workbench/projects").json()["items"]
        project = next((item for item in existing if item["brand_name"] == "蔚来"), None)
        if project is None:
            project = client.post(
                "/api/v1/workbench/projects",
                json={"brand_name": "蔚来", "website": "https://www.nio.cn/"},
            ).json()
        parent = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={
                "run_type": "reconnaissance",
                "input_snapshot": {"region": "中国大陆", "platforms": ["deepseek"]},
            },
        ).json()
        assets = client.post("/api/v1/research-cases/nio/bootstrap").json()
        link_response = client.post(
            f"/api/v1/workbench/runs/{parent['id']}/assets",
            json={
                "research_run_id": assets["research_run_id"],
                "prompt_set_id": assets["prompt_set_id"],
            },
        )
        assert link_response.status_code == 200
        child_response = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={
                "run_type": "incremental",
                "parent_run_id": parent["id"],
                "input_snapshot": {"platforms": ["doubao"]},
            },
        )
        reuse_response = client.get(
            f"/api/v1/workbench/runs/{child_response.json()['id']}/reuse"
        )

    assert child_response.status_code == 201
    child = child_response.json()
    assert child["input_snapshot"]["region"] == "中国大陆"
    by_key = {stage["stage_key"]: stage for stage in child["stages"]}
    assert by_key["public_research"]["status"] == "skipped"
    assert by_key["public_research"]["output_refs"] == [
        f"research_run:{assets['research_run_id']}"
    ]
    decisions = {item["evidence_key"]: item for item in reuse_response.json()["items"]}
    assert decisions["public_research"]["decision"] == "reused"
    assert decisions["ai_sampling"]["decision"] == "invalidated"


def test_project_expert_configuration_updates_without_overwriting_history() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        response = client.patch(
            f"/api/v1/workbench/projects/{project['id']}",
            json={
                "industry": "家用净水",
                "competitors": ["竞品甲", "竞品乙"],
                "source_scope": ["official", "media", "community"],
                "platforms": ["DeepSeek"],
            },
        )

    assert response.status_code == 200
    detail = response.json()
    assert detail["settings"]["competitors"] == ["竞品甲", "竞品乙"]
    assert detail["settings"]["platforms"] == ["DeepSeek"]


def test_prepare_reconnaissance_creates_draft_prompts_but_not_fake_research() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        client.patch(
            f"/api/v1/workbench/projects/{project['id']}",
            json={"industry": "家用净水"},
        )
        run = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "reconnaissance"},
        ).json()
        response = client.post(f"/api/v1/workbench/runs/{run['id']}/prepare")

    assert response.status_code == 200
    prepared = response.json()
    assert 3 <= len(prepared["exploration_prompts"]) <= 5
    assert prepared["selected_platform"] is None
    by_key = {stage["stage_key"]: stage for stage in prepared["run"]["stages"]}
    assert by_key["scope_confirmation"]["status"] == "completed"
    assert by_key["public_research"]["status"] == "pending"
    assert by_key["ai_sampling"]["status"] == "pending"


def test_user_can_resume_browser_sampling_after_resolving_challenge() -> None:
    with TestClient(app) as client:
        project = _create_project(client)
        run = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "reconnaissance"},
        ).json()
        client.post(
            f"/api/v1/workbench/runs/{run['id']}/stages/ai_sampling/checkpoint",
            json={"reason": "challenge_required"},
        )
        response = client.post(
            f"/api/v1/workbench/runs/{run['id']}/stages/ai_sampling/resume",
            json={"resolution": "challenge_resolved"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert response.json()["reason"] is None


def test_approved_real_report_completes_run_as_read_only_history() -> None:
    with TestClient(app) as client:
        projects = client.get("/api/v1/workbench/projects").json()["items"]
        project = next(item for item in projects if item["brand_name"] == "蔚来")
        parent = project["latest_run"]
        run = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "diagnostic", "parent_run_id": parent["id"]},
        ).json()
        assets = client.post("/api/v1/reference-cases/nio/bootstrap").json()
        linked = client.post(
            f"/api/v1/workbench/runs/{run['id']}/assets",
            json={"experiment_id": assets["experiment_id"], "report_id": assets["report_id"]},
        )
        assert linked.status_code == 200
        experiments = client.get(
            f"/api/v1/experiments?brand_id={project['brand_id']}"
        ).json()["items"]
        assert next(item for item in experiments if item["id"] == assets["experiment_id"])[
            "sample_role"
        ] == "formal_baseline"
        response = client.post(
            f"/api/v1/workbench/runs/{run['id']}/review",
            json={"approved": True, "note": "已核对公开案例口径"},
        )

    assert response.status_code == 200
    reviewed = response.json()
    assert reviewed["status"] == "completed"
    assert reviewed["current_stage"] is None
    assert reviewed["stages"][-1]["status"] == "completed"
    with TestClient(app) as client:
        mutation = client.post(
            f"/api/v1/workbench/runs/{reviewed['id']}/stages/ai_sampling/checkpoint",
            json={"reason": "challenge_required"},
        )
    assert mutation.status_code == 409


def test_arbitrary_live_research_import_is_partial_until_quality_gate_passes() -> None:
    captured_at = "2026-07-16T10:00:00Z"
    with TestClient(app) as client:
        project = _create_project(client)
        run = client.post(
            f"/api/v1/workbench/projects/{project['id']}/runs",
            json={"run_type": "reconnaissance"},
        ).json()
        response = client.post(
            f"/api/v1/workbench/runs/{run['id']}/research-import",
            json={
                "name": "测试品牌实时摸底",
                "version": f"live-{uuid4().hex[:8]}",
                "acquisition_source": "live_web_research",
                "sources": [
                    {
                        "source_key": "official-home",
                        "source_type": "brand_website",
                        "source_tier": "official",
                        "url": "https://example.com",
                        "title": "品牌官网",
                        "publisher": "测试品牌",
                        "status": "reachable",
                        "evidence_excerpt": "官网公开说明该品牌提供测试产品。",
                        "captured_at": captured_at,
                    }
                ],
                "facts": [
                    {
                        "fact_key": "product-scope",
                        "category": "product",
                        "subject": "测试品牌",
                        "predicate": "产品范围",
                        "value": "测试产品",
                        "source_ids": ["official-home"],
                        "evidence_summary": "来自品牌官网公开页面。",
                    }
                ],
            },
        )

    assert response.status_code == 200
    imported = response.json()
    assert imported["data_source"] == "live_web_research"
    assert imported["research_gate"]["research_complete"] is False
    by_key = {stage["stage_key"]: stage for stage in imported["run"]["stages"]}
    assert by_key["public_research"]["status"] == "partial"
    assert by_key["ai_sampling"]["status"] == "pending"
    assert "live_web_research" in imported["run"]["data_sources"]
