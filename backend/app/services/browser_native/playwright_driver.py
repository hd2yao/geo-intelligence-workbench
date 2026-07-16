from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable


@dataclass(frozen=True)
class PlaywrightSession:
    context: Any
    page: Any


async def _default_factory() -> Any:
    try:
        from playwright.async_api import async_playwright
    except ImportError as error:
        raise RuntimeError(
            "缺少 Playwright；请在 backend 虚拟环境安装 requirements.txt"
        ) from error
    return await async_playwright().start()


class PlaywrightPersistentDriver:
    """启动专用持久 Profile；不会连接或复制用户的默认 Chrome Profile。"""

    def __init__(
        self,
        *,
        factory: Callable[[], Awaitable[Any]] = _default_factory,
    ) -> None:
        self._factory = factory
        self._playwright: Any | None = None
        self._context: Any | None = None

    async def start(
        self,
        profile_path: Path | str,
        start_url: str,
        *,
        headed: bool = True,
    ) -> PlaywrightSession:
        if self._context is not None:
            raise RuntimeError("浏览器驱动已经启动")
        profile = Path(profile_path).expanduser().resolve()
        profile.mkdir(parents=True, exist_ok=True)
        self._playwright = await self._factory()
        try:
            self._context = await self._playwright.chromium.launch_persistent_context(
                profile,
                channel="chrome",
                headless=not headed,
                chromium_sandbox=True,
                accept_downloads=False,
                viewport=None,
            )
            page = self._context.pages[0] if self._context.pages else await self._context.new_page()
            await page.goto(start_url, wait_until="domcontentloaded", timeout=60_000)
            return PlaywrightSession(context=self._context, page=page)
        except Exception:
            await self.close()
            raise

    async def close(self) -> None:
        context, playwright = self._context, self._playwright
        self._context = None
        self._playwright = None
        if context is not None:
            await context.close()
        if playwright is not None:
            await playwright.stop()
