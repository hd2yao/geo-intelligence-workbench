from __future__ import annotations

from pathlib import Path

import pytest

from app.services.browser_native.contracts import BrowserJob
from app.services.browser_native.platforms.deepseek import DeepSeekConnector
from app.services.browser_native.platforms.qwen import QWEN_CONFIG
from app.services.browser_native.playwright_driver import PlaywrightSession


class FakeLocator:
    def __init__(
        self,
        *,
        visible: bool = False,
        text: str = "",
        count: int = 0,
        attributes: dict[str, str] | None = None,
    ) -> None:
        self.visible = visible
        self.text = text
        self.item_count = count
        self.attributes = attributes or {}
        self.clicked = False
        self.filled: str | None = None
        self.pressed: str | None = None
        self.first = self
        self.last = self

    async def is_visible(self, **kwargs: object) -> bool:
        return self.visible

    async def click(self) -> None:
        self.clicked = True
        self.attributes["aria-pressed"] = "true"

    async def fill(self, value: str) -> None:
        self.filled = value

    async def press(self, value: str) -> None:
        self.pressed = value

    async def count(self) -> int:
        return self.item_count

    def nth(self, index: int) -> "FakeLocator":
        return self

    async def inner_text(self) -> str:
        return self.text

    async def get_attribute(self, name: str) -> str | None:
        return self.attributes.get(name)

    async def evaluate(self, expression: str) -> str:
        return f"<section>{self.text}</section>"

    async def screenshot(self, **kwargs: object) -> bytes:
        return b"scoped-png"


class FakePage:
    def __init__(self, mapping: dict[str, FakeLocator]) -> None:
        self.mapping = mapping
        self.urls: list[str] = []

    def locator(self, selector: str) -> FakeLocator:
        return self.mapping.get(selector, FakeLocator())

    async def goto(self, url: str, **kwargs: object) -> None:
        self.urls.append(url)

class FakeDriver:
    def __init__(self, page: FakePage) -> None:
        self.page = page
        self.closed = False

    async def start(self, profile_path: Path, start_url: str, *, headed: bool = True):
        return PlaywrightSession(context=object(), page=self.page)

    async def close(self) -> None:
        self.closed = True


def _job() -> BrowserJob:
    return BrowserJob(
        workspace_id="workspace-1",
        platform="DeepSeek",
        prompt_key="prompt-1",
        prompt="新能源汽车推荐",
        repetition=1,
        throttle_seconds=0,
    )


@pytest.mark.asyncio
async def test_deepseek_playbook_uses_real_semantic_controls_and_extracts_answer(
    tmp_path: Path,
) -> None:
    input_box = FakeLocator(visible=True)
    search_toggle = FakeLocator(
        visible=True,
        attributes={"aria-pressed": "false"},
    )
    answer = FakeLocator(visible=True, text="1. 蔚来\n2. 问界", count=1)
    page = FakePage(
        {
            "textarea[placeholder*='DeepSeek']": input_box,
            ".ds-toggle-button:has-text('智能搜索')": search_toggle,
            ".ds-markdown": answer,
        }
    )
    driver = FakeDriver(page)
    connector = DeepSeekConnector(driver=driver, stable_seconds=0)

    preflight = await connector.preflight(_job(), tmp_path / "profile")
    await connector.open_fresh_conversation(_job())
    await connector.enable_search(_job())
    await connector.submit_prompt(_job())
    await connector.wait_for_answer(_job())
    extraction = await connector.extract(_job())
    evidence = await connector.capture_evidence(_job())
    await connector.close()

    assert preflight.status == "ready"
    assert search_toggle.clicked is True
    assert input_box.filled == "新能源汽车推荐"
    assert input_box.pressed == "Enter"
    assert extraction.answer == "1. 蔚来\n2. 问界"
    assert evidence.html == "<section>1. 蔚来\n2. 问界</section>"
    assert evidence.screenshot == b"scoped-png"
    assert driver.closed is True


def test_qwen_playbook_separates_final_answer_from_thinking_container() -> None:
    assert "[contenteditable='true']" in QWEN_CONFIG.input_selectors
    assert QWEN_CONFIG.automatic_search is True
    assert QWEN_CONFIG.search_observed_selectors == ()
    assert QWEN_CONFIG.answer_selectors == (
        ".answer-common-card #qk-markdown-react.qk-markdown-complete",
    )
