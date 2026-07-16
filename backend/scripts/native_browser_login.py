from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.browser_native.platforms import get_platform
from app.services.browser_native.playwright_driver import PlaywrightPersistentDriver
from app.services.browser_native.profile_manager import (
    ProfileManager,
    resolve_login_confirmation,
)


DEFAULT_PROFILE_ROOT = BACKEND_ROOT / "data" / "browser_profiles"


async def login(platform_key: str, workspace_id: str, profile_root: Path) -> None:
    platform = get_platform(platform_key)
    manager = ProfileManager(profile_root)
    profile_path = manager.profile_path(workspace_id, platform.key)
    manager.set_login_state(workspace_id, platform.key, "login_required")
    driver = PlaywrightPersistentDriver()
    try:
        await driver.start(profile_path, platform.start_url, headed=True)
        print(f"已打开 {platform.label} 的专用浏览器 Profile。")
        print("请只在浏览器页面中完成登录、验证码或安全确认；脚本不会读取密码。")
        confirmation = await asyncio.to_thread(
            input,
            "确认可正常对话请输入 READY；遇到人机验证请输入 CHALLENGE；其他输入保持待登录：",
        )
        state = resolve_login_confirmation(confirmation)
        manager.set_login_state(workspace_id, platform.key, state)
        print(f"{platform.label} 登录状态已标记为 {state}。")
    except KeyboardInterrupt:
        manager.set_login_state(workspace_id, platform.key, "login_required")
        raise
    finally:
        await driver.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="建立 GEO 网页原生采集专用登录态")
    parser.add_argument("platform", choices=["deepseek", "doubao", "qwen", "chatgpt", "gemini"])
    parser.add_argument("--workspace", default="default", help="GEO 工作区标识")
    parser.add_argument(
        "--profile-root",
        type=Path,
        default=DEFAULT_PROFILE_ROOT,
        help="专用浏览器 Profile 根目录",
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    asyncio.run(login(arguments.platform, arguments.workspace, arguments.profile_root))
