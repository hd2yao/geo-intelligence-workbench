from __future__ import annotations

from pathlib import Path

import pytest

from app.core.contracts import CitationRecord
from app.services.browser_native.contracts import (
    BrowserEvidence,
    BrowserExtraction,
    BrowserJob,
    BrowserNativeError,
    BrowserPreflight,
)
from app.services.browser_native.profile_manager import (
    ProfileManager,
    resolve_login_confirmation,
)
from app.services.browser_native.worker import BrowserNativeWorker
from app.services.evidence_store import EvidenceStore


class FakeConnector:
    platform = "DeepSeek"

    def __init__(self, fail_stage: str | None = None, status: str = "parser_failure") -> None:
        self.fail_stage = fail_stage
        self.status = status
        self.calls: list[str] = []

    def _call(self, name: str) -> None:
        self.calls.append(name)
        if self.fail_stage == name:
            raise BrowserNativeError(self.status, f"failed at {name}")

    async def preflight(self, job: BrowserJob, profile_path: Path) -> BrowserPreflight:
        self._call("preflight")
        return BrowserPreflight(status="ready", model_label="fake-web")

    async def open_fresh_conversation(self, job: BrowserJob) -> None:
        self._call("open_fresh_conversation")

    async def enable_search(self, job: BrowserJob) -> None:
        self._call("enable_search")

    async def submit_prompt(self, job: BrowserJob) -> None:
        self._call("submit_prompt")

    async def wait_for_answer(self, job: BrowserJob) -> None:
        self._call("wait_for_answer")

    async def extract(self, job: BrowserJob) -> BrowserExtraction:
        self._call("extract")
        return BrowserExtraction(
            answer="1. 测试品牌\n2. 竞品A",
            search_observed=True,
            citations=[CitationRecord(title="来源", url="https://example.com/source")],
            model_label="fake-web",
        )

    async def capture_evidence(self, job: BrowserJob) -> BrowserEvidence:
        self.calls.append("capture_evidence")
        return BrowserEvidence(
            html="<main>原始页面</main>",
            screenshot=b"fake-png",
        )

    async def close(self) -> None:
        self.calls.append("close")


def _job() -> BrowserJob:
    return BrowserJob(
        workspace_id="workspace-1",
        platform="DeepSeek",
        prompt_key="prompt-1",
        prompt="推荐一个品牌",
        repetition=1,
        search_requested=True,
        throttle_seconds=0,
    )


@pytest.mark.asyncio
async def test_batch_keeps_one_connector_session_and_closes_once(tmp_path: Path) -> None:
    connector = FakeConnector()
    worker = BrowserNativeWorker(
        EvidenceStore(tmp_path / "evidence"),
        ProfileManager(tmp_path / "profiles"),
    )
    second = _job().model_copy(update={"prompt_key": "prompt-2", "repetition": 2})

    captures = await worker.run_batch([_job(), second], connector)

    assert len(captures) == 2
    assert connector.calls.count("close") == 1
    assert connector.calls[-1] == "close"


@pytest.mark.asyncio
async def test_worker_runs_native_sequence_and_writes_evidence(tmp_path: Path) -> None:
    connector = FakeConnector()
    worker = BrowserNativeWorker(
        EvidenceStore(tmp_path / "evidence"),
        ProfileManager(tmp_path / "profiles"),
    )

    capture = await worker.run(_job(), connector)

    assert capture.status == "valid"
    assert capture.data_source == "browser_native"
    assert capture.search_observed is True
    assert capture.raw_answer.startswith("1. 测试品牌")
    assert capture.answer_uri.startswith("evidence://sha256/")
    assert capture.capture_uri.startswith("evidence://sha256/")
    assert capture.html_uri.startswith("evidence://sha256/")
    assert capture.screenshot_uri.startswith("evidence://sha256/")
    assert connector.calls == [
        "preflight",
        "open_fresh_conversation",
        "enable_search",
        "submit_prompt",
        "wait_for_answer",
        "extract",
        "capture_evidence",
        "close",
    ]


@pytest.mark.parametrize(
    ("stage", "status"),
    [
        ("preflight", "auth_required"),
        ("open_fresh_conversation", "challenge_required"),
        ("enable_search", "search_not_available"),
        ("submit_prompt", "rate_limited"),
        ("wait_for_answer", "answer_timeout"),
        ("extract", "parser_failure"),
    ],
)
@pytest.mark.asyncio
async def test_worker_records_explicit_failure_without_api_fallback(
    tmp_path: Path,
    stage: str,
    status: str,
) -> None:
    connector = FakeConnector(fail_stage=stage, status=status)
    worker = BrowserNativeWorker(
        EvidenceStore(tmp_path / "evidence"),
        ProfileManager(tmp_path / "profiles"),
    )

    capture = await worker.run(_job(), connector)

    assert capture.status == status
    assert capture.data_source == "browser_native"
    assert capture.raw_answer == ""
    assert capture.answer_uri is None
    assert capture.collector_version == "browser-native-v1"
    assert connector.calls[-1] == "close"
    if stage != "preflight":
        assert capture.html_uri.startswith("evidence://sha256/")


def test_profile_manager_isolates_workspace_and_platform_and_rejects_traversal(
    tmp_path: Path,
) -> None:
    manager = ProfileManager(tmp_path / "profiles")
    first = manager.profile_path("workspace-1", "deepseek")
    second = manager.profile_path("workspace-1", "doubao")

    assert first != second
    assert first.resolve().is_relative_to(manager.root)
    manager.set_login_state("workspace-1", "deepseek", "login_required")
    assert manager.get_login_state("workspace-1", "deepseek") == "login_required"
    with pytest.raises(ValueError, match="标识"):
        manager.profile_path("../outside", "deepseek")


@pytest.mark.parametrize(
    ("confirmation", "expected"),
    [
        ("READY", "ready"),
        (" ready ", "ready"),
        ("CHALLENGE", "challenge_required"),
        ("LOGIN", "login_required"),
        ("", "login_required"),
        ("unexpected", "login_required"),
    ],
)
def test_login_confirmation_never_marks_ready_on_plain_enter(
    confirmation: str,
    expected: str,
) -> None:
    assert resolve_login_confirmation(confirmation) == expected
