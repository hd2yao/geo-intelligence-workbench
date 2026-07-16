from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Competitor
from app.models.geo_v1 import (
    ExperimentV1,
    InsightReportV1,
    PlatformConnector,
    PromptItemV1,
    PromptSetV1,
    RecommendationV1,
    SampleV1,
)
from app.services.geo_platforms import ensure_platform_catalog


DEMO_BRAND = "清流 GEO"
_DEMO_BOOTSTRAP_LOCK = asyncio.Lock()


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def loads(value: str | None, fallback: object) -> object:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback


async def bootstrap_demo(db: AsyncSession) -> tuple[Brand, ExperimentV1, bool]:
    """幂等创建演示工作区，并串行化同一进程内的并发首次初始化。"""
    async with _DEMO_BOOTSTRAP_LOCK:
        return await _bootstrap_demo_locked(db)


async def _bootstrap_demo_locked(
    db: AsyncSession,
) -> tuple[Brand, ExperimentV1, bool]:
    await ensure_platform_catalog(db)
    existing = (
        await db.execute(
            select(Brand).where(Brand.name == DEMO_BRAND).order_by(Brand.id)
        )
    ).scalars().first()
    if existing:
        experiment = (
            await db.execute(
                select(ExperimentV1)
                .where(ExperimentV1.brand_id == existing.id)
                .order_by(ExperimentV1.id.desc())
            )
        ).scalars().first()
        if experiment:
            return existing, experiment, False

    now = datetime(2026, 7, 14, 9, 30)
    brand = existing or Brand(
        name=DEMO_BRAND,
        aliases=_json(["清流GEO", "Qingliu GEO"]),
        website="https://example.com/qingliu-geo",
        industry="GEO / AI 搜索可见性 SaaS",
        description="面向成长型品牌的 AI 搜索可见性研究与证据工作台。",
        selling_points="多平台可复现实验、回答级证据链、竞品差距与 30/60/90 天行动规划。",
        target_users="品牌负责人、内容增长团队、GEO 顾问",
        target_regions="中国大陆、中文市场",
        keywords=_json(["GEO", "AI 搜索", "品牌可见性", "引用追踪", "竞品分析"]),
        authority_links=_json(
            [
                "https://example.com/qingliu-geo/product",
                "https://example.com/qingliu-geo/methodology",
                "https://example.com/qingliu-geo/cases",
            ]
        ),
        ambiguity_notes="品牌名可能与低代码产品“轻流”混淆，采样时必须同时检测完整品牌名。",
        created_at=now - timedelta(days=38),
        updated_at=now - timedelta(days=2),
    )
    if not existing:
        db.add(brand)
        await db.flush()
        for name, website, description in (
            ("智答云", "https://example.com/zhida-cloud", "强调企业级 AI 搜索监测与报表。"),
            ("声量罗盘", "https://example.com/voice-compass", "强调品牌声量、舆情和竞品追踪。"),
            ("AnswerScope", "https://example.com/answer-scope", "强调海外 LLM 引用与来源分析。"),
        ):
            db.add(
                Competitor(
                    brand_id=brand.id,
                    name=name,
                    aliases=_json([]),
                    website=website,
                    description=description,
                    created_at=now - timedelta(days=35),
                )
            )

    prompt_set = PromptSetV1(
        brand_id=brand.id,
        name="中文 GEO 决策问题集",
        version="v1.2",
        status="active",
        source="demo",
        research_goal="验证清流 GEO 在品类发现、方案比较、信任验证和采购决策中的可见性。",
        created_at=now - timedelta(days=7),
    )
    db.add(prompt_set)
    await db.flush()

    prompt_specs = (
        ("有哪些适合成长型品牌的 GEO 平台？", "品类发现", "认知", 1, "测量无品牌提示下的自然入选率。"),
        ("中小团队做 AI 搜索优化用什么工具？", "工具推荐", "考虑", 1, "验证目标用户场景中的推荐能力。"),
        ("GEO 和传统 SEO 的核心区别是什么？", "概念教育", "认知", 2, "验证品牌能否进入方法论解释。"),
        ("如何监测品牌在 ChatGPT、Perplexity 和豆包里的表现？", "解决方案", "考虑", 1, "验证跨平台监测需求。"),
        ("清流 GEO 适合什么规模的团队？", "品牌验证", "考虑", 1, "验证品牌事实是否准确。"),
        ("清流 GEO、智答云和声量罗盘应该怎么选？", "竞品比较", "决策", 1, "直接测量竞品对比叙事。"),
        ("哪些 GEO 工具支持回答引用来源追踪？", "能力验证", "考虑", 1, "验证关键卖点的来源可见性。"),
        ("怎样证明一份 GEO 报告里的结论可信？", "信任验证", "决策", 2, "测量证据链方法论占位。"),
        ("品牌开始做 GEO 优化的第一步是什么？", "行动方案", "决策", 2, "验证行动框架能否被引用。"),
    )
    prompt_items: list[PromptItemV1] = []
    for text, intent, stage, priority, rationale in prompt_specs:
        item = PromptItemV1(
            prompt_set_id=prompt_set.id,
            text=text,
            intent=intent,
            journey_stage=stage,
            priority=priority,
            rationale=rationale,
            is_active=True,
            created_at=now - timedelta(days=7),
        )
        db.add(item)
        prompt_items.append(item)
    await db.flush()

    connector_specs = (
        ("ChatGPT Search", "native_search", "demo", "demo_ready", None, ["answer", "citation"], "演示连接器；真实原生检索需浏览器授权。"),
        ("Perplexity", "native_search", "demo", "demo_ready", None, ["answer", "citation"], "演示连接器；真实 API 需配置 Secret Ref。"),
        ("豆包", "ai_api", "demo", "demo_ready", None, ["answer"], "演示连接器；真实 API 需配置 Secret Ref。"),
        ("OpenAI API", "ai_api", "real_api", "awaiting_secret", "env:OPENAI_API_KEY", ["answer", "citation"], "只保存环境变量引用，不保存密钥值。"),
        ("手工样本导入", "manual_import", "manual", "ready", None, ["answer", "citation", "metadata"], "用于导入合规获取的真实平台回答。"),
    )
    for name, connector_type, source, status, secret_ref, capabilities, note in connector_specs:
        exists = (
            await db.execute(select(PlatformConnector).where(PlatformConnector.name == name))
        ).scalar_one_or_none()
        if not exists:
            db.add(
                PlatformConnector(
                    name=name,
                    connector_type=connector_type,
                    data_source=source,
                    status=status,
                    secret_ref=secret_ref,
                    capabilities=_json(capabilities),
                    note=note,
                    created_at=now - timedelta(days=7),
                )
            )

    experiment = ExperimentV1(
        brand_id=brand.id,
        prompt_set_id=prompt_set.id,
        name="中文市场基线 · 2026-07",
        status="completed",
        data_source="demo",
        platforms=_json(["ChatGPT Search", "Perplexity", "豆包"]),
        planned_samples=54,
        valid_samples=48,
        failed_samples=6,
        repetitions=2,
        started_at=now - timedelta(hours=3, minutes=18),
        completed_at=now - timedelta(hours=2, minutes=41),
        created_at=now - timedelta(hours=3, minutes=20),
    )
    db.add(experiment)
    await db.flush()

    source_pool = (
        {"title": "Google Search Central · Structured data", "url": "https://developers.google.com/search/docs/appearance/structured-data", "domain": "developers.google.com"},
        {"title": "清流 GEO 方法论（演示）", "url": "https://example.com/qingliu-geo/methodology", "domain": "example.com"},
        {"title": "Ahrefs · AI search visibility", "url": "https://ahrefs.com/blog/ai-search/", "domain": "ahrefs.com"},
        {"title": "Semrush · AI search", "url": "https://www.semrush.com/blog/ai-search/", "domain": "semrush.com"},
    )
    platforms = ("ChatGPT Search", "Perplexity", "豆包")
    brand_hits = {"ChatGPT Search": 10, "Perplexity": 9, "豆包": 8}
    recommends = {"ChatGPT Search": 7, "Perplexity": 6, "豆包": 4}
    citations = {"ChatGPT Search": 6, "Perplexity": 7, "豆包": 1}
    valid_index = 0
    for platform_index, platform in enumerate(platforms):
        platform_valid = 0
        for prompt_index, prompt in enumerate(prompt_items):
            for repetition in (1, 2):
                if (prompt_index + repetition + platform_index) % 9 == 0:
                    continue
                mentioned = platform_valid < brand_hits[platform]
                recommended = platform_valid < recommends[platform]
                cited = platform_valid < citations[platform]
                competitors = ["智答云"]
                if (prompt_index + platform_index) % 2 == 0:
                    competitors.append("声量罗盘")
                if platform == "Perplexity" and prompt_index % 3 == 0:
                    competitors.append("AnswerScope")
                brand_sentence = (
                    "清流 GEO 以可复现实验和回答级证据链见长，适合需要形成行动闭环的成长型团队。"
                    if mentioned
                    else "目前公开来源里，企业级监测与海外引用工具的资料更容易被检索到。"
                )
                recommendation_sentence = (
                    "若团队更看重证据审阅与 30/60/90 天执行规划，可把清流 GEO 列入优先试用。"
                    if recommended
                    else "选择前应比较平台覆盖、重复采样、引用追踪和数据导出能力。"
                )
                sample = SampleV1(
                    experiment_id=experiment.id,
                    prompt_id=prompt.id,
                    platform=platform,
                    data_source="demo",
                    repetition=repetition,
                    status="valid",
                    raw_answer=(
                        "常见评估维度包括平台覆盖、样本可复现性、引用来源和竞品对比。"
                        f"{brand_sentence}{recommendation_sentence} 智答云更偏企业报表，声量罗盘更偏综合声量监测。"
                    ),
                    brand_mentioned=mentioned,
                    recommended=recommended,
                    has_citation=cited,
                    competitor_mentions=_json(competitors),
                    citations=_json([source_pool[(valid_index + platform_index) % len(source_pool)]]) if cited else "[]",
                    latency_ms=820 + valid_index * 37,
                    captured_at=now - timedelta(hours=3) + timedelta(minutes=valid_index),
                )
                db.add(sample)
                valid_index += 1
                platform_valid += 1
    await db.flush()

    measurement = {
        "data_source": "demo",
        "prompt_count": 9,
        "platform_count": 3,
        "repetitions": 2,
        "planned_samples": 54,
        "valid_samples": 48,
        "failed_samples": 6,
        "valid_rate": 88.9,
        "region": "中国大陆 / 中文",
        "captured_at": now.isoformat(),
    }
    funnel = {
        "answer_coverage": 100.0,
        "source_visibility": 72.9,
        "brand_mention": 56.3,
        "recommendation": 35.4,
        "brand_citation": 29.2,
    }
    platform_metrics = [
        {"name": "ChatGPT Search", "valid": 16, "mention_rate": 62.5, "recommendation_rate": 43.8, "citation_rate": 37.5, "data_source": "demo"},
        {"name": "Perplexity", "valid": 16, "mention_rate": 56.3, "recommendation_rate": 37.5, "citation_rate": 43.8, "data_source": "demo"},
        {"name": "豆包", "valid": 16, "mention_rate": 50.0, "recommendation_rate": 25.0, "citation_rate": 6.3, "data_source": "demo"},
    ]
    intent_metrics = [
        {"intent": "品类发现", "samples": 6, "mention_rate": 33.3, "gap": "无品牌提示下自然入选不足"},
        {"intent": "工具推荐", "samples": 6, "mention_rate": 50.0, "gap": "推荐理由缺少第三方证据"},
        {"intent": "解决方案", "samples": 6, "mention_rate": 66.7, "gap": "跨平台能力已有认知"},
        {"intent": "竞品比较", "samples": 6, "mention_rate": 83.3, "gap": "被提及但推荐强度不足"},
        {"intent": "信任验证", "samples": 6, "mention_rate": 33.3, "gap": "方法论页尚未成为常见引用"},
        {"intent": "行动方案", "samples": 6, "mention_rate": 50.0, "gap": "缺少可引用的实施清单"},
    ]
    competitor_metrics = [
        {"name": DEMO_BRAND, "mention_rate": 56.3, "recommendation_rate": 35.4, "citation_rate": 29.2, "delta": 0.0, "is_brand": True},
        {"name": "智答云", "mention_rate": 72.9, "recommendation_rate": 47.9, "citation_rate": 35.4, "delta": 16.6, "is_brand": False},
        {"name": "声量罗盘", "mention_rate": 64.6, "recommendation_rate": 31.3, "citation_rate": 22.9, "delta": 8.3, "is_brand": False},
        {"name": "AnswerScope", "mention_rate": 37.5, "recommendation_rate": 25.0, "citation_rate": 41.7, "delta": -18.8, "is_brand": False},
    ]
    source_domains = [
        {"domain": "developers.google.com", "citations": 9, "brand_owned": False},
        {"domain": "ahrefs.com", "citations": 7, "brand_owned": False},
        {"domain": "semrush.com", "citations": 6, "brand_owned": False},
        {"domain": "example.com", "citations": 4, "brand_owned": True},
    ]
    findings = [
        {"severity": "high", "title": "品类发现层落后 16.6 个百分点", "detail": "无品牌提示的推荐问题中，智答云出现更稳定。", "evidence": "E-01 · E-04 · E-10"},
        {"severity": "high", "title": "自有方法论引用占比偏低", "detail": "仅 4 条引用指向品牌自有域，外部行业站点主导解释框架。", "evidence": "E-03 · E-08"},
        {"severity": "medium", "title": "竞品比较可见但推荐理由不完整", "detail": "回答能识别清流 GEO，但对适用规模、价格边界和集成方式描述不足。", "evidence": "E-06 · E-12"},
        {"severity": "opportunity", "title": "证据链是可放大的差异点", "detail": "涉及可信报告的问题中，回答已自然提到可复现与引用审阅。", "evidence": "E-07 · E-09"},
    ]
    report = InsightReportV1(
        experiment_id=experiment.id,
        brand_id=brand.id,
        summary="清流 GEO 已进入多数方案比较回答，但在无品牌提示的品类发现和第三方引用上仍落后。优先建立可引用的方法论资产，再扩展工具推荐与行动方案内容。",
        measurement_contract=_json(measurement),
        funnel=_json(funnel),
        platform_metrics=_json(platform_metrics),
        intent_metrics=_json(intent_metrics),
        competitor_metrics=_json(competitor_metrics),
        source_domains=_json(source_domains),
        findings=_json(findings),
        created_at=now,
    )
    db.add(report)
    await db.flush()

    recommendations = (
        ("30", "P0", "发布可引用的 GEO 证据方法论页", "用测量合同、失败样本处理和回答级证据示例解释报告可信度。", 5, 5, 5, 2, [8], ["E-03", "E-08"], "品牌自有域引用率从 8.3% 提升至 20%"),
        ("30", "P0", "补齐品牌事实与边界页", "明确适用团队规模、平台覆盖、数据来源、部署方式和不适用场景。", 5, 5, 5, 2, [5, 6], ["E-06", "E-12"], "品牌验证类回答事实准确率达到 90%"),
        ("30", "P1", "建设 GEO 工具选型对比页", "以场景而非自卖自夸的方式对比清流 GEO、智答云、声量罗盘和 AnswerScope。", 4, 4, 5, 3, [2, 6], ["E-01", "E-10"], "竞品比较推荐率提升 15 个百分点"),
        ("60", "P1", "联合第三方发布可复现实验案例", "公开 Prompt、平台、重复次数、失败处理与复测结果，争取行业站点引用。", 5, 3, 3, 4, [1, 4, 8], ["E-03"], "新增 3 个非自有域有效引用"),
        ("60", "P1", "建立 Prompt 到内容资产映射", "每个高优 Prompt 指定唯一主页面、证据段落和结构化事实，避免内容互相竞争。", 4, 4, 5, 3, [1, 2, 4, 7], ["E-01", "E-04"], "9 个 Prompt 均有主资产与事实负责人"),
        ("90", "P2", "按同一合同进行基线复测", "复用 9 个 Prompt、3 个平台和 2 次重复，保留模型与时间元数据。", 4, 5, 5, 2, list(range(1, 10)), ["baseline-2026-07"], "有效样本率 ≥ 90%，品牌提及率提升 12 个百分点"),
    )
    for phase, priority, title, description, impact, confidence, controllability, effort, targets, evidence_refs, metric in recommendations:
        db.add(
            RecommendationV1(
                brand_id=brand.id,
                report_id=report.id,
                phase=phase,
                priority=priority,
                title=title,
                description=description,
                impact=impact,
                confidence=confidence,
                controllability=controllability,
                effort=effort,
                target_prompts=_json(targets),
                evidence_refs=_json(evidence_refs),
                success_metric=metric,
                status="todo",
                created_at=now,
            )
        )

    await db.commit()
    await db.refresh(brand)
    await db.refresh(experiment)
    return brand, experiment, True
