from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Literal


LoginState = Literal["unknown", "login_required", "ready", "challenge_required"]
_SAFE_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")


def resolve_login_confirmation(value: str) -> LoginState:
    """把人工确认转换为状态；只有明确输入 READY 才能标记为已登录。"""
    normalized = value.strip().upper()
    if normalized == "READY":
        return "ready"
    if normalized == "CHALLENGE":
        return "challenge_required"
    return "login_required"


class ProfileManager:
    """只管理专用 Chrome Profile 路径和非敏感登录状态。"""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def profile_path(self, workspace_id: str, platform: str) -> Path:
        self._validate_id(workspace_id)
        self._validate_id(platform)
        path = (self.root / workspace_id / platform / "user-data").resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Profile 路径不能逃逸根目录")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def set_login_state(
        self,
        workspace_id: str,
        platform: str,
        state: LoginState,
    ) -> None:
        if state not in {"unknown", "login_required", "ready", "challenge_required"}:
            raise ValueError("无效的登录状态")
        state_path = self._state_path(workspace_id, platform)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(
            json.dumps({"state": state}, ensure_ascii=False),
            encoding="utf-8",
        )

    def get_login_state(self, workspace_id: str, platform: str) -> LoginState:
        state_path = self._state_path(workspace_id, platform)
        if not state_path.exists():
            return "unknown"
        value = json.loads(state_path.read_text(encoding="utf-8")).get("state", "unknown")
        if value not in {"unknown", "login_required", "ready", "challenge_required"}:
            return "unknown"
        return value

    def _state_path(self, workspace_id: str, platform: str) -> Path:
        profile = self.profile_path(workspace_id, platform)
        return profile.parent / "login-state.json"

    @staticmethod
    def _validate_id(value: str) -> None:
        if not _SAFE_ID.fullmatch(value):
            raise ValueError("工作区和平台标识只能包含字母、数字、短横线和下划线")
