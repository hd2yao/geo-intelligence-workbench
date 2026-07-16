from __future__ import annotations

from app.services.browser_native.platforms import PLATFORMS
from app.services.browser_native.playwright_connector import (
    PlaywrightPlatformConfig,
    PlaywrightPlatformConnector,
)


_ENTRY = PLATFORMS["qwen"]
QWEN_CONFIG = PlaywrightPlatformConfig(
    key=_ENTRY.key,
    label=_ENTRY.label,
    start_url=_ENTRY.start_url,
    input_selectors=("[contenteditable='true']", "[role='textbox']", "textarea"),
    answer_selectors=(
        ".answer-common-card #qk-markdown-react.qk-markdown-complete",
    ),
    automatic_search=True,
    send_selectors=("button[aria-label*='发送']", "button:has(#qwpcicon-sendChat)"),
    auth_selectors=("text=登录", "text=注册"),
    challenge_selectors=("text=拖拽到这里", "text=请选择所有符合", "text=安全验证", "text=验证码"),
    citation_selectors=(".answer-common-card a[href]",),
    search_observed_selectors=(),
    model_label="千问 Web",
)


class QwenConnector(PlaywrightPlatformConnector):
    def __init__(self, **kwargs: object) -> None:
        super().__init__(QWEN_CONFIG, **kwargs)
