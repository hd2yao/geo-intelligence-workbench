from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.geo_v1 import PlatformConnector


PLATFORM_CATALOG = (
    {
        "name": "DeepSeek",
        "market": "domestic",
        "vendor": "DeepSeek",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "reference_available",
        "default_weight": 100,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": True, "native_search": True, "web_search": True, "api": True},
        "note": "已导入蔚来公开参考案例；新的真实采样仍需浏览器授权。",
    },
    {
        "name": "豆包",
        "market": "domestic",
        "vendor": "字节跳动",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 95,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": "varies", "native_search": True, "web_search": True, "api": True},
        "note": "消费端原生回答与火山方舟 API 分开测量，当前未授权真实采样。",
    },
    {
        "name": "通义千问",
        "market": "domestic",
        "vendor": "阿里云",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 90,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": "varies", "native_search": True, "web_search": True, "api": True},
        "note": "千问消费端与 DashScope API 分开记录，避免把 API 回答当作原生搜索。",
    },
    {
        "name": "腾讯元宝",
        "market": "domestic",
        "vendor": "腾讯",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 85,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": "varies", "native_search": True, "web_search": True, "api": True},
        "note": "元宝原生检索与混元 API 分开建实验，当前未授权真实采样。",
    },
    {
        "name": "百度文心一言",
        "market": "domestic",
        "vendor": "百度",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 80,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": "varies", "native_search": True, "web_search": True, "api": True},
        "note": "文心消费端与千帆 API 分开测量，当前未授权真实采样。",
    },
    {
        "name": "Kimi",
        "market": "domestic",
        "vendor": "月之暗面",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 75,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": "varies", "native_search": True, "web_search": True, "api": True},
        "note": "纳入国内补充样本池；权重可按品牌受众和行业重新配置。",
    },
    {
        "name": "ChatGPT Search",
        "market": "global",
        "vendor": "OpenAI",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 100,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": True, "native_search": True, "web_search": True, "api": True},
        "note": "海外默认高权重平台；原生搜索与 API Web Search 分开测量。",
    },
    {
        "name": "Gemini",
        "market": "global",
        "vendor": "Google",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 90,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": True, "native_search": True, "web_search": True, "api": True},
        "note": "用于覆盖 Google 生态；消费端与 Grounding API 分开记录。",
    },
    {
        "name": "Perplexity",
        "market": "global",
        "vendor": "Perplexity",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 85,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": True, "native_search": True, "web_search": True, "api": True},
        "note": "引用可见性强，适合来源占位与竞品证据分析。",
    },
    {
        "name": "Claude",
        "market": "global",
        "vendor": "Anthropic",
        "surface": "consumer_search",
        "connector_type": "native_search",
        "data_source": "native_search",
        "status": "awaiting_authorization",
        "default_weight": 75,
        "auth_type": "browser_session",
        "capabilities": {"answer": True, "citations": True, "native_search": True, "web_search": True, "api": True},
        "note": "海外补充平台；可按目标市场渗透率调整项目内权重。",
    },
    {
        "name": "OpenAI API",
        "market": "infrastructure",
        "vendor": "OpenAI",
        "surface": "developer_api",
        "connector_type": "ai_api",
        "data_source": "real_api",
        "status": "awaiting_secret",
        "default_weight": 0,
        "auth_type": "secret_ref",
        "secret_ref": "env:OPENAI_API_KEY",
        "capabilities": {"answer": True, "citations": True, "native_search": False, "web_search": True, "api": True},
        "note": "自动化执行通道；只保存 Secret Ref，不等同于 ChatGPT 消费端。",
    },
    {
        "name": "手工样本导入",
        "market": "import",
        "vendor": "GEO Lens",
        "surface": "dataset_import",
        "connector_type": "manual_import",
        "data_source": "manual",
        "status": "ready",
        "default_weight": 0,
        "auth_type": "none",
        "capabilities": {"answer": True, "citations": True, "native_search": False, "web_search": False, "api": False, "metadata": True},
        "note": "导入合规取得的真实或公开参考样本，必须保留来源与采样合同。",
    },
)


async def ensure_platform_catalog(db: AsyncSession) -> None:
    """幂等升级平台目录；扩展字段暂存于 capabilities JSON，兼容现有库。"""
    existing = {
        row.name: row
        for row in (
            await db.execute(select(PlatformConnector))
        ).scalars().all()
    }
    now = datetime(2026, 7, 15, 10, 0)
    for spec in PLATFORM_CATALOG:
        metadata = {
            "market": spec["market"],
            "vendor": spec["vendor"],
            "surface": spec["surface"],
            "default_weight": spec["default_weight"],
            "auth_type": spec["auth_type"],
            **spec["capabilities"],
        }
        connector = existing.get(spec["name"])
        if connector is None:
            connector = PlatformConnector(name=spec["name"], created_at=now)
            db.add(connector)
        connector.connector_type = spec["connector_type"]
        runtime_state = connector.status in {"ready", "challenge_required"}
        connector.data_source = connector.data_source if runtime_state else spec["data_source"]
        connector.status = connector.status if runtime_state else spec["status"]
        connector.secret_ref = spec.get("secret_ref")
        connector.capabilities = json.dumps(metadata, ensure_ascii=False)
        connector.note = connector.note if runtime_state else spec["note"]
    await db.flush()
