from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic
from typing import Any

from app.core.contracts import CitationRecord
from app.services.browser_native.contracts import (
    BrowserEvidence,
    BrowserExtraction,
    BrowserJob,
    BrowserNativeError,
    BrowserPreflight,
)
from app.services.browser_native.playwright_driver import PlaywrightPersistentDriver


@dataclass(frozen=True)
class PlaywrightPlatformConfig:
    key: str
    label: str
    start_url: str
    input_selectors: tuple[str, ...]
    answer_selectors: tuple[str, ...]
    search_selectors: tuple[str, ...] = ()
    new_chat_selectors: tuple[str, ...] = ()
    send_selectors: tuple[str, ...] = ()
    auth_selectors: tuple[str, ...] = ()
    challenge_selectors: tuple[str, ...] = ()
    citation_selectors: tuple[str, ...] = ()
    search_observed_selectors: tuple[str, ...] = ()
    automatic_search: bool = False
    model_label: str | None = None


class PlaywrightPlatformConnector:
    def __init__(
        self,
        config: PlaywrightPlatformConfig,
        *,
        driver: Any | None = None,
        headed: bool = True,
        timeout_seconds: float = 180,
        stable_seconds: float = 2,
        preflight_timeout_seconds: float = 20,
    ) -> None:
        self.config = config
        self.platform = config.label
        self.driver = driver or PlaywrightPersistentDriver()
        self.headed = headed
        self.timeout_seconds = timeout_seconds
        self.stable_seconds = stable_seconds
        self.preflight_timeout_seconds = preflight_timeout_seconds
        self.page: Any | None = None

    async def preflight(self, job: BrowserJob, profile_path: Any) -> BrowserPreflight:
        if self.page is None:
            session = await self.driver.start(
                profile_path,
                self.config.start_url,
                headed=self.headed,
            )
            self.page = session.page
        await self._wait_until_ready()
        return BrowserPreflight(status="ready", model_label=self.config.model_label)

    async def _wait_until_ready(self) -> None:
        deadline = monotonic() + self.preflight_timeout_seconds
        auth_seen = False
        while monotonic() < deadline:
            if await self._first_visible(self.config.challenge_selectors) is not None:
                raise BrowserNativeError("challenge_required", f"{self.platform} 需要人工验证")
            if await self._first_visible(self.config.input_selectors) is not None:
                return
            auth_seen = auth_seen or await self._first_visible(self.config.auth_selectors) is not None
            await asyncio.sleep(0.25)
        if auth_seen:
            raise BrowserNativeError("auth_required", f"{self.platform} 需要登录")
        raise BrowserNativeError("parser_failure", f"{self.platform} 未找到对话输入框")

    async def open_fresh_conversation(self, job: BrowserJob) -> None:
        page = self._require_page()
        control = await self._first_visible(self.config.new_chat_selectors)
        if control is not None:
            await control.click()
            return
        await page.goto(
            self.config.start_url,
            wait_until="domcontentloaded",
            timeout=60_000,
        )
        await self._wait_until_ready()

    async def enable_search(self, job: BrowserJob) -> None:
        if self.config.automatic_search:
            return
        control = await self._first_visible(self.config.search_selectors)
        if control is None:
            raise BrowserNativeError(
                "search_not_available",
                f"{self.platform} 当前页面未找到原生搜索入口",
            )
        if await control.get_attribute("aria-pressed") != "true":
            await control.click()

    async def submit_prompt(self, job: BrowserJob) -> None:
        input_box = await self._first_visible(self.config.input_selectors)
        if input_box is None:
            raise BrowserNativeError("parser_failure", "提交前输入框不可用")
        await input_box.fill(job.prompt)
        send = await self._first_visible(self.config.send_selectors)
        if send is not None:
            await send.click()
        else:
            await input_box.press("Enter")

    async def wait_for_answer(self, job: BrowserJob) -> None:
        answers = self._answer_locator()
        deadline = monotonic() + self.timeout_seconds
        last_text = ""
        stable_since: float | None = None
        while monotonic() < deadline:
            if await self._first_visible(self.config.challenge_selectors) is not None:
                raise BrowserNativeError(
                    "challenge_required",
                    f"{self.platform} 在提交后要求人工验证",
                )
            count = await answers.count()
            text = (await answers.nth(count - 1).inner_text()).strip() if count else ""
            if text and text == last_text:
                stable_since = stable_since or monotonic()
                if monotonic() - stable_since >= self.stable_seconds:
                    return
            else:
                last_text = text
                stable_since = monotonic() if text else None
            await asyncio.sleep(0.25)
        if not last_text:
            raise BrowserNativeError("answer_timeout", "等待回答超时")
        raise BrowserNativeError("answer_timeout", "回答在超时时间内未稳定")

    async def extract(self, job: BrowserJob) -> BrowserExtraction:
        answers = self._answer_locator()
        count = await answers.count()
        if not count:
            raise BrowserNativeError("empty_answer", "没有可提取的回答")
        answer = (await answers.nth(count - 1).inner_text()).strip()
        if not answer:
            raise BrowserNativeError("empty_answer", "回答正文为空")
        citations = await self._extract_citations()
        search_observed = bool(citations) or await self._any_visible(
            self.config.search_observed_selectors
        )
        return BrowserExtraction(
            answer=answer,
            search_observed=search_observed,
            citations=citations,
            model_label=self.config.model_label,
        )

    async def capture_evidence(self, job: BrowserJob) -> BrowserEvidence:
        answers = self._answer_locator()
        count = await answers.count()
        if count:
            target = answers.nth(count - 1)
        else:
            target = await self._first_visible(self.config.input_selectors)
        if target is None:
            return BrowserEvidence()
        return BrowserEvidence(
            html=await target.evaluate("element => element.outerHTML"),
            screenshot=await target.screenshot(type="png"),
        )

    async def close(self) -> None:
        self.page = None
        await self.driver.close()

    async def _extract_citations(self) -> list[CitationRecord]:
        page = self._require_page()
        results: list[CitationRecord] = []
        seen: set[str] = set()
        order = 1
        for selector in self.config.citation_selectors:
            locator = page.locator(selector)
            for index in range(await locator.count()):
                item = locator.nth(index)
                href = await item.get_attribute("href")
                if not href or not href.startswith(("http://", "https://")) or href in seen:
                    continue
                seen.add(href)
                title = (await item.inner_text()).strip()
                results.append(CitationRecord(title=title[:500], url=href, order=order))
                order += 1
        return results

    async def _first_visible(self, selectors: tuple[str, ...]) -> Any | None:
        page = self._require_page()
        for selector in selectors:
            locator = page.locator(selector).first
            try:
                if await locator.is_visible(timeout=750):
                    return locator
            except Exception:
                continue
        return None

    async def _any_visible(self, selectors: tuple[str, ...]) -> bool:
        return await self._first_visible(selectors) is not None

    def _answer_locator(self) -> Any:
        page = self._require_page()
        if not self.config.answer_selectors:
            raise BrowserNativeError("parser_failure", "平台未配置回答选择器")
        return page.locator(", ".join(self.config.answer_selectors))

    def _require_page(self) -> Any:
        if self.page is None:
            raise BrowserNativeError("navigation_failure", "浏览器页面尚未启动")
        return self.page
