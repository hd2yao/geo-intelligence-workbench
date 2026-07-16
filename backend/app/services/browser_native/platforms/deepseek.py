from __future__ import annotations

from app.services.browser_native.platforms import PLATFORMS
from app.services.browser_native.playwright_connector import (
    PlaywrightPlatformConfig,
    PlaywrightPlatformConnector,
)


_ENTRY = PLATFORMS["deepseek"]
DEEPSEEK_CONFIG = PlaywrightPlatformConfig(
    key=_ENTRY.key,
    label=_ENTRY.label,
    start_url=_ENTRY.start_url,
    input_selectors=("textarea[placeholder*='DeepSeek']", "textarea[name='search']"),
    answer_selectors=(".ds-markdown",),
    search_selectors=(".ds-toggle-button:has-text('智能搜索')",),
    auth_selectors=("text=登录", "text=注册"),
    challenge_selectors=("text=拖拽到这里", "text=请选择所有符合", "text=验证"),
    citation_selectors=(".ds-markdown a[href]",),
    search_observed_selectors=("text=搜索到", "text=已搜索"),
    model_label="DeepSeek Web",
)


class DeepSeekConnector(PlaywrightPlatformConnector):
    def __init__(self, **kwargs: object) -> None:
        super().__init__(DEEPSEEK_CONFIG, **kwargs)
