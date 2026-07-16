from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformEntry:
    key: str
    label: str
    start_url: str
    market: str
    calibration_status: str = "login_pending"


PLATFORMS: dict[str, PlatformEntry] = {
    "deepseek": PlatformEntry(
        key="deepseek",
        label="DeepSeek",
        start_url="https://chat.deepseek.com/",
        market="CN",
    ),
    "doubao": PlatformEntry(
        key="doubao",
        label="豆包",
        start_url="https://www.doubao.com/chat/",
        market="CN",
    ),
    "qwen": PlatformEntry(
        key="qwen",
        label="千问",
        start_url="https://www.qianwen.com/",
        market="CN",
    ),
    "chatgpt": PlatformEntry(
        key="chatgpt",
        label="ChatGPT Search",
        start_url="https://chatgpt.com/",
        market="GLOBAL",
    ),
    "gemini": PlatformEntry(
        key="gemini",
        label="Gemini",
        start_url="https://gemini.google.com/app",
        market="GLOBAL",
    ),
}


def get_platform(key: str) -> PlatformEntry:
    try:
        return PLATFORMS[key]
    except KeyError as error:
        supported = ", ".join(PLATFORMS)
        raise ValueError(f"不支持的平台：{key}；可选：{supported}") from error

