from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.browser_native.platforms import get_platform
from app.services.browser_native.playwright_driver import PlaywrightPersistentDriver
from app.services.browser_native.profile_manager import ProfileManager


DEFAULT_PROFILE_ROOT = BACKEND_ROOT / "data" / "browser_profiles"
SAFE_ATTRIBUTES = ("role", "aria-label", "placeholder", "data-testid", "title", "contenteditable")
PROBES = {
    "deepseek": (
        "textarea",
        "[contenteditable='true']",
        "button:has-text('联网搜索')",
        "text=联网搜索",
        "button:has-text('新对话')",
        "button[aria-label]",
        "button[title]",
        "button[data-testid]",
        "[role='button'][aria-label]",
        ".ds-markdown",
        "main a[href]",
    ),
    "doubao": ("textarea", "[contenteditable='true']", "text=联网搜索", "text=新对话"),
    "qwen": ("textarea", "[contenteditable='true']", "text=联网搜索", "text=新对话"),
    "chatgpt": (
        "#prompt-textarea",
        "[contenteditable='true']",
        "[data-message-author-role='assistant']",
        "button[aria-label*='Search']",
        "button:has-text('Search')",
    ),
    "gemini": ("textarea", "[contenteditable='true']", "message-content", "text=New chat"),
}


async def probe(platform_key: str, workspace_id: str, profile_root: Path) -> None:
    platform = get_platform(platform_key)
    profile = ProfileManager(profile_root).profile_path(workspace_id, platform.key)
    driver = PlaywrightPersistentDriver()
    try:
        session = await driver.start(profile, platform.start_url, headed=True)
        await session.page.wait_for_timeout(2_000)
        results = []
        for selector in PROBES[platform_key]:
            locator = session.page.locator(selector)
            count = await locator.count()
            visible = 0
            attributes: dict[str, str] = {}
            for index in range(min(count, 5)):
                item = locator.nth(index)
                if await item.is_visible():
                    visible += 1
                    if not attributes:
                        for name in SAFE_ATTRIBUTES:
                            value = await item.get_attribute(name)
                            if value:
                                attributes[name] = value[:160]
            results.append(
                {"selector": selector, "count": count, "visible": visible, "attributes": attributes}
            )
        print(json.dumps(results, ensure_ascii=False, indent=2))
    finally:
        await driver.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="只读探测平台语义控件，不导出页面内容或登录数据")
    parser.add_argument("platform", choices=sorted(PROBES))
    parser.add_argument("--workspace", default="default")
    parser.add_argument("--profile-root", type=Path, default=DEFAULT_PROFILE_ROOT)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    asyncio.run(probe(arguments.platform, arguments.workspace, arguments.profile_root))
