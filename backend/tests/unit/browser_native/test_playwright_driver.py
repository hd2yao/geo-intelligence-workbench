from __future__ import annotations

from pathlib import Path

import pytest

from app.services.browser_native.playwright_driver import PlaywrightPersistentDriver


class FakePage:
    def __init__(self) -> None:
        self.urls: list[str] = []

    async def goto(self, url: str, **kwargs: object) -> None:
        self.urls.append(url)


class FakeContext:
    def __init__(self, pages: list[FakePage] | None = None) -> None:
        self.pages = pages or []
        self.closed = False

    async def new_page(self) -> FakePage:
        page = FakePage()
        self.pages.append(page)
        return page

    async def close(self) -> None:
        self.closed = True


class FakeChromium:
    def __init__(self, context: FakeContext) -> None:
        self.context = context
        self.launch_args: tuple[Path, dict[str, object]] | None = None

    async def launch_persistent_context(
        self,
        user_data_dir: Path,
        **kwargs: object,
    ) -> FakeContext:
        self.launch_args = (user_data_dir, kwargs)
        return self.context


class FakePlaywright:
    def __init__(self, context: FakeContext) -> None:
        self.chromium = FakeChromium(context)
        self.stopped = False

    async def stop(self) -> None:
        self.stopped = True


@pytest.mark.asyncio
async def test_driver_launches_headed_chrome_with_dedicated_persistent_profile(
    tmp_path: Path,
) -> None:
    context = FakeContext()
    playwright = FakePlaywright(context)

    async def factory() -> FakePlaywright:
        return playwright

    driver = PlaywrightPersistentDriver(factory=factory)
    session = await driver.start(
        profile_path=tmp_path / "dedicated-profile",
        start_url="https://chat.example.com",
        headed=True,
    )

    profile, kwargs = playwright.chromium.launch_args or (None, {})
    assert profile == (tmp_path / "dedicated-profile").resolve()
    assert kwargs["channel"] == "chrome"
    assert kwargs["headless"] is False
    assert kwargs["chromium_sandbox"] is True
    assert session.page.urls == ["https://chat.example.com"]
    await driver.close()
    assert context.closed is True
    assert playwright.stopped is True


@pytest.mark.asyncio
async def test_driver_reuses_initial_page_instead_of_creating_extra_tab(tmp_path: Path) -> None:
    existing = FakePage()
    context = FakeContext([existing])
    playwright = FakePlaywright(context)

    async def factory() -> FakePlaywright:
        return playwright

    driver = PlaywrightPersistentDriver(factory=factory)
    session = await driver.start(tmp_path / "profile", "https://example.com")

    assert session.page is existing
    assert len(context.pages) == 1
    assert existing.urls == ["https://example.com"]
