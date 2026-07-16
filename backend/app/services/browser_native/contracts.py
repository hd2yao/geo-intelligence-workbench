from __future__ import annotations

from pathlib import Path
from typing import Literal, Protocol

from pydantic import Field

from app.core.contracts import CaptureStatus, CitationRecord, StrictModel


class BrowserJob(StrictModel):
    workspace_id: str = Field(min_length=1, max_length=80)
    platform: str = Field(min_length=1, max_length=120)
    platform_key: str | None = Field(
        default=None,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$",
    )
    prompt_key: str = Field(min_length=1, max_length=160)
    prompt: str = Field(min_length=1)
    repetition: int = Field(ge=1)
    search_requested: bool = True
    throttle_seconds: float = Field(default=2.0, ge=0, le=120)
    region: str | None = None
    language: str | None = None


class BrowserPreflight(StrictModel):
    status: Literal["ready"] = "ready"
    model_label: str | None = None


class BrowserExtraction(StrictModel):
    answer: str = Field(min_length=1)
    search_observed: bool = False
    citations: list[CitationRecord] = Field(default_factory=list)
    model_label: str | None = None


class BrowserEvidence(StrictModel):
    html: str | None = None
    screenshot: bytes | None = None


class BrowserNativeError(RuntimeError):
    def __init__(self, status: CaptureStatus, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


class BrowserNativeConnector(Protocol):
    platform: str

    async def preflight(self, job: BrowserJob, profile_path: Path) -> BrowserPreflight: ...

    async def open_fresh_conversation(self, job: BrowserJob) -> None: ...

    async def enable_search(self, job: BrowserJob) -> None: ...

    async def submit_prompt(self, job: BrowserJob) -> None: ...

    async def wait_for_answer(self, job: BrowserJob) -> None: ...

    async def extract(self, job: BrowserJob) -> BrowserExtraction: ...

    async def capture_evidence(self, job: BrowserJob) -> BrowserEvidence: ...

    async def close(self) -> None: ...
