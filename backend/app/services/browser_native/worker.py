from __future__ import annotations

import asyncio
from hashlib import sha256

from app.core.contracts import CaptureEnvelope, GeoDataSource
from app.services.browser_native.contracts import (
    BrowserEvidence,
    BrowserExtraction,
    BrowserJob,
    BrowserNativeConnector,
    BrowserNativeError,
)
from app.services.browser_native.profile_manager import ProfileManager
from app.services.evidence_store import EvidenceStore


def _sample_key(job: BrowserJob) -> str:
    raw = f"{job.workspace_id}|{job.platform}|{job.prompt_key}|{job.repetition}"
    return f"native-{sha256(raw.encode('utf-8')).hexdigest()[:24]}"


def _uri(digest: str) -> str:
    return f"evidence://sha256/{digest}"


class BrowserNativeWorker:
    def __init__(
        self,
        evidence_store: EvidenceStore,
        profile_manager: ProfileManager,
    ) -> None:
        self.evidence_store = evidence_store
        self.profile_manager = profile_manager

    async def run(
        self,
        job: BrowserJob,
        connector: BrowserNativeConnector,
        *,
        close_connector: bool = True,
    ) -> CaptureEnvelope:
        sample_key = _sample_key(job)
        profile_path = self.profile_manager.profile_path(
            job.workspace_id,
            job.platform_key or job.platform,
        )
        extraction: BrowserExtraction | None = None
        status = "valid"
        model_label: str | None = None

        try:
            preflight = await connector.preflight(job, profile_path)
            model_label = preflight.model_label
            await connector.open_fresh_conversation(job)
            if job.search_requested:
                await connector.enable_search(job)
            if job.throttle_seconds:
                await asyncio.sleep(job.throttle_seconds)
            await connector.submit_prompt(job)
            await connector.wait_for_answer(job)
            extraction = await connector.extract(job)
            model_label = extraction.model_label or model_label
        except BrowserNativeError as error:
            status = error.status

        evidence = await self._best_effort_evidence(job, connector)
        metadata = {
            "sample_key": sample_key,
            "prompt_key": job.prompt_key,
            "platform": job.platform,
            "repetition": job.repetition,
            "status": status,
            "data_source": GeoDataSource.BROWSER_NATIVE.value,
        }
        answer_uri = None
        html_uri = None
        screenshot_uri = None
        if extraction is not None:
            answer_artifact = self.evidence_store.put_text(
                "answer_text",
                extraction.answer,
                metadata=metadata,
            )
            answer_uri = _uri(answer_artifact.sha256)
        if evidence.html is not None:
            html_artifact = self.evidence_store.put_bytes(
                "raw_html",
                evidence.html.encode("utf-8"),
                metadata=metadata,
                media_type="text/html; charset=utf-8",
            )
            html_uri = _uri(html_artifact.sha256)
        if evidence.screenshot is not None:
            screenshot_artifact = self.evidence_store.put_bytes(
                "screenshot",
                evidence.screenshot,
                metadata=metadata,
                media_type="image/png",
            )
            screenshot_uri = _uri(screenshot_artifact.sha256)

        if close_connector:
            await self._best_effort_close(connector)

        capture = CaptureEnvelope(
            sample_key=sample_key,
            prompt_key=job.prompt_key,
            prompt=job.prompt,
            platform=job.platform,
            data_source=GeoDataSource.BROWSER_NATIVE,
            repetition=job.repetition,
            status=status,
            raw_answer=extraction.answer if extraction is not None else "",
            search_requested=job.search_requested,
            search_observed=extraction.search_observed if extraction is not None else False,
            citations=extraction.citations if extraction is not None else [],
            model_label=model_label,
            region=job.region,
            language=job.language,
            answer_uri=answer_uri,
            screenshot_uri=screenshot_uri,
            html_uri=html_uri,
            collector_version="browser-native-v1",
        )
        capture_artifact = self.evidence_store.put_json(
            "capture_envelope",
            capture.model_dump(mode="json"),
            metadata=metadata,
        )
        return capture.model_copy(update={"capture_uri": _uri(capture_artifact.sha256)})

    async def run_batch(
        self,
        jobs: list[BrowserJob],
        connector: BrowserNativeConnector,
    ) -> list[CaptureEnvelope]:
        captures: list[CaptureEnvelope] = []
        try:
            for job in jobs:
                captures.append(
                    await self.run(job, connector, close_connector=False)
                )
            return captures
        finally:
            await self._best_effort_close(connector)

    @staticmethod
    async def _best_effort_evidence(
        job: BrowserJob,
        connector: BrowserNativeConnector,
    ) -> BrowserEvidence:
        try:
            return await connector.capture_evidence(job)
        except Exception:
            return BrowserEvidence()

    @staticmethod
    async def _best_effort_close(connector: BrowserNativeConnector) -> None:
        try:
            await connector.close()
        except Exception:
            return
