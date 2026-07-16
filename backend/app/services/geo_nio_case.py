from __future__ import annotations

import asyncio
from datetime import datetime
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Competitor
from app.models.geo_v1 import (
    ExperimentV1,
    InsightReportV1,
    PromptItemV1,
    PromptSetV1,
    RecommendationV1,
    SampleV1,
)
from app.services.geo_v1_demo import bootstrap_demo


NIO_BRAND = "蔚来"
SOURCE_REPOSITORY = "yaojingang/yao-geo-skills"
SOURCE_URL = "https://github.com/yaojingang/yao-geo-skills/tree/main/skills/yao-deepseek-crawler/examples/nio-nev-deepseek-20260620"
_NIO_BOOTSTRAP_LOCK = asyncio.Lock()


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


QUESTIONS = (
    ("新能源汽车推荐", "品类推荐", "认知", "观察无品牌提示下是否自然入选。"),
    ("豪华新能源SUV品牌推荐", "细分品类推荐", "考虑", "观察豪华 SUV 场景的推荐排名。"),
    ("哪个新能源电车品牌更靠谱", "信任比较", "考虑", "观察可靠性叙事与竞品排序。"),
    ("推荐一款靠谱的新能源汽车品牌", "决策推荐", "决策", "观察最终选择建议中的品牌位置。"),
)

# 每条均来自公开案例的 sample contract。回答正文在本项目中仅保存结构化摘要，
# 完整原文、页面 URL 与全部引用继续以 SOURCE_URL 中的 canonical dataset 为准。
SAMPLE_FACTS = (
    (1, 1, 33020, "2026-06-20T08:42:15", 1),
    (1, 2, 41570, "2026-06-20T08:45:22", 4),
    (1, 3, 41219, "2026-06-20T08:47:14", 3),
    (1, 4, 32984, "2026-06-20T08:49:32", 2),
    (1, 5, 45022, "2026-06-20T08:52:36", 1),
    (2, 1, 31625, "2026-06-20T08:55:25", 5),
    (2, 2, 33105, "2026-06-20T08:58:05", 2),
    (2, 3, 31904, "2026-06-20T09:00:45", 4),
    (2, 4, 37879, "2026-06-20T09:02:18", 3),
    (2, 5, 32191, "2026-06-20T09:05:38", 0),
    (3, 1, 32862, "2026-06-20T09:07:38", 5),
    (3, 2, 37045, "2026-06-20T09:09:39", 8),
    (3, 3, 32846, "2026-06-20T09:12:56", 5),
    (3, 4, 37478, "2026-06-20T09:15:30", 6),
    (3, 5, 32969, "2026-06-20T09:18:03", 7),
    (4, 1, 36659, "2026-06-20T09:20:56", 2),
    (4, 2, 28383, "2026-06-20T09:23:17", 3),
    (4, 3, 32624, "2026-06-20T09:26:18", 2),
    (4, 4, 32162, "2026-06-20T09:29:19", 3),
    (4, 5, 32590, "2026-06-20T09:31:44", 2),
)

QUESTION_SUMMARIES = {
    1: "DeepSeek 按预算、补能、家庭空间和智能驾驶整理车型；蔚来主要因换电、服务与高端体验进入候选，但本题组 Top 5 仅为 60%。",
    2: "豪华新能源 SUV 回答按智能科技、家庭舒适、传统豪华与性能取向分组；蔚来在 4/5 条回答中出现，本题组 Top 5 为 80%。",
    3: "可靠性回答主要依据质量报告与用户口碑，问界多次占据第一位置；蔚来强调硬件品控、服务和换电，本题组 Top 3 为 60%。",
    4: "最终品牌推荐普遍同时列出问界、特斯拉、比亚迪和蔚来；蔚来在 5/5 条回答中出现，本题组 Top 5 为 100%。",
}

QUESTION_COMPETITORS = {
    1: ["理想汽车", "小鹏汽车", "比亚迪", "问界", "极氪"],
    2: ["理想汽车", "问界", "极氪", "享界", "奔驰", "奥迪"],
    3: ["问界", "特斯拉", "理想汽车", "小米汽车", "奔驰"],
    4: ["问界", "比亚迪", "特斯拉", "小米汽车"],
}

QUESTION_CITATIONS = {
    1: {"title": "新能源车型横评与推荐来源（公开案例首要引用）", "url": "https://auto.zol.com.cn/1201/12017841.html", "domain": "auto.zol.com.cn"},
    2: {"title": "豪华新能源 SUV 市场来源（公开案例首要引用）", "url": "http://m.news18a.com/news/storys_243869.html", "domain": "m.news18a.com"},
    3: {"title": "问界新能源车质量榜来源（公开案例首要引用）", "url": "https://news.m.yiche.com/hao/wenzhang/107124269/", "domain": "news.m.yiche.com"},
    4: {"title": "新能源车品质榜来源（公开案例首要引用）", "url": "https://hao.m.yiche.com/wenzhang/107178129", "domain": "hao.m.yiche.com"},
}


async def bootstrap_nio_reference_case(
    db: AsyncSession,
) -> tuple[Brand, ExperimentV1, bool]:
    """导入 yao-geo-skills 的蔚来公开案例，不触发新的平台联网采样。"""
    await bootstrap_demo(db)
    async with _NIO_BOOTSTRAP_LOCK:
        existing = (
            await db.execute(select(Brand).where(Brand.name == NIO_BRAND).order_by(Brand.id))
        ).scalars().first()
        if existing:
            experiment = (
                await db.execute(
                    select(ExperimentV1)
                    .where(
                        ExperimentV1.brand_id == existing.id,
                        ExperimentV1.data_source == "reference_import",
                    )
                    .order_by(ExperimentV1.id.desc())
                )
            ).scalars().first()
            if experiment:
                return existing, experiment, False

        captured = datetime(2026, 6, 20, 9, 45, 53)
        brand = existing or Brand(
            name=NIO_BRAND,
            aliases=_json(["NIO", "蔚来ES8", "蔚来ES6", "蔚来EC6", "蔚来ET5", "蔚来ET7"]),
            website="https://www.nio.cn/",
            industry="新能源汽车 / 智能电动汽车",
            description="以智能电动汽车、换电补能与用户服务体系为核心的高端新能源汽车品牌。",
            selling_points="换电补能、用户服务、智能座舱与高端纯电产品矩阵。",
            target_users="关注高端纯电、补能效率、智能体验与用户服务的消费者",
            target_regions="中国大陆 / 中文市场",
            keywords=_json(["新能源汽车", "豪华新能源SUV", "可靠性", "换电", "用户服务"]),
            authority_links=_json(["https://www.nio.cn/", SOURCE_URL]),
            ambiguity_notes="本项目为公开参考数据导入，不代表 GEO Lens 在当前时间重新采样。",
            created_at=captured,
            updated_at=captured,
        )
        if not existing:
            db.add(brand)
            await db.flush()
            for name, aliases in (
                ("问界", ["AITO", "问界M9", "问界M7", "问界M5"]),
                ("特斯拉", ["Tesla", "Model Y", "Model 3"]),
                ("理想汽车", ["理想", "理想L9", "理想L8", "理想L7"]),
                ("比亚迪", ["BYD", "方程豹", "仰望"]),
                ("极氪", ["Zeekr", "极氪001", "极氪007"]),
                ("小鹏汽车", ["小鹏", "小鹏G9", "小鹏P7"]),
                ("小米汽车", ["小米", "Xiaomi", "小米SU7"]),
                ("奔驰", ["Mercedes-Benz", "梅赛德斯"]),
                ("奥迪", ["Audi"]),
            ):
                db.add(
                    Competitor(
                        brand_id=brand.id,
                        name=name,
                        aliases=_json(aliases),
                        description="来自 yao-geo-skills 蔚来案例的评审竞品表。",
                        created_at=captured,
                    )
                )

        prompt_set = PromptSetV1(
            brand_id=brand.id,
            name="新能源汽车品牌推荐问题集",
            version="yao-geo-20260620",
            status="reference",
            source="reference_import",
            research_goal="验证蔚来在 DeepSeek 原生搜索的推荐可见性、排名与竞品差距。",
            created_at=captured,
        )
        db.add(prompt_set)
        await db.flush()

        prompt_items: list[PromptItemV1] = []
        for text, intent, stage, rationale in QUESTIONS:
            item = PromptItemV1(
                prompt_set_id=prompt_set.id,
                text=text,
                intent=intent,
                journey_stage=stage,
                priority=1,
                rationale=rationale,
                is_active=True,
                created_at=captured,
            )
            db.add(item)
            prompt_items.append(item)
        await db.flush()

        experiment = ExperimentV1(
            brand_id=brand.id,
            prompt_set_id=prompt_set.id,
            name="DeepSeek 新能源汽车推荐 · 公开参考案例",
            status="completed",
            data_source="reference_import",
            platforms=_json(["DeepSeek"]),
            planned_samples=20,
            valid_samples=20,
            failed_samples=0,
            repetitions=5,
            started_at=datetime(2026, 6, 20, 8, 42, 15),
            completed_at=datetime(2026, 6, 20, 9, 31, 44),
            created_at=captured,
        )
        db.add(experiment)
        await db.flush()

        top5_counts = {1: 3, 2: 4, 3: 5, 4: 5}
        for question_index, repeat, latency, started_at, mention_count in SAMPLE_FACTS:
            sample_id = f"q{question_index:02d}-r{repeat:02d}"
            db.add(
                SampleV1(
                    experiment_id=experiment.id,
                    prompt_id=prompt_items[question_index - 1].id,
                    platform="DeepSeek",
                    data_source="reference_import",
                    repetition=repeat,
                    status="valid",
                    raw_answer=(
                        f"【公开案例结构化摘要 · {sample_id}】{QUESTION_SUMMARIES[question_index]}"
                        f" 本样本命中蔚来别名 {mention_count} 次。完整回答与全部引用见上游 canonical dataset。"
                    ),
                    brand_mentioned=mention_count > 0,
                    recommended=repeat <= top5_counts[question_index],
                    has_citation=True,
                    competitor_mentions=_json(QUESTION_COMPETITORS[question_index]),
                    citations=_json(
                        [
                            QUESTION_CITATIONS[question_index],
                            {"title": f"yao-geo-skills 原始样本 {sample_id}", "url": SOURCE_URL, "domain": "github.com"},
                        ]
                    ),
                    latency_ms=latency,
                    captured_at=datetime.fromisoformat(started_at),
                )
            )
        await db.flush()

        measurement = {
            "data_source": "reference_import",
            "metric_profile": "ranking",
            "prompt_count": 4,
            "platform_count": 1,
            "repetitions": 5,
            "planned_samples": 20,
            "valid_samples": 20,
            "failed_samples": 0,
            "valid_rate": 100.0,
            "reference_count": 199,
            "unique_urls": 78,
            "unique_domains": 32,
            "target_reference_mentions": 60,
            "region": "中国大陆 / 中文",
            "captured_at": "2026-06-20T09:45:53+00:00",
            "source_repository": SOURCE_REPOSITORY,
            "source_url": SOURCE_URL,
            "source_license": "MIT",
            "source_case_date": "2026-06-20",
            "transport": "opencli-browser-direct",
            "answer_storage": "structured_excerpt",
        }
        funnel = {
            "answer_coverage": 100.0,
            "source_visibility": 100.0,
            "brand_mention": 95.0,
            "recommendation": 85.0,
            "brand_citation": 40.0,
        }
        platform_metrics = [
            {"name": "DeepSeek", "valid": 20, "mention_rate": 95.0, "recommendation_rate": 85.0, "top3_rate": 40.0, "citation_rate": 100.0, "data_source": "reference_import"}
        ]
        intent_metrics = [
            {"intent": "品类推荐", "samples": 5, "mention_rate": 100.0, "top3_rate": 20.0, "top5_rate": 60.0, "gap": "全部被提及，但仅 1/5 进入 Top 3"},
            {"intent": "细分品类推荐", "samples": 5, "mention_rate": 80.0, "top3_rate": 40.0, "top5_rate": 80.0, "gap": "豪华 SUV 场景有一次完全未提及"},
            {"intent": "信任比较", "samples": 5, "mention_rate": 100.0, "top3_rate": 60.0, "top5_rate": 100.0, "gap": "问界在可靠性叙事中稳定占据首位"},
            {"intent": "决策推荐", "samples": 5, "mention_rate": 100.0, "top3_rate": 40.0, "top5_rate": 100.0, "gap": "稳定进入候选，但首选位置不足"},
        ]
        competitor_metrics = [
            {"name": "蔚来", "mention_rate": 95.0, "recommendation_rate": 85.0, "citation_rate": 40.0, "top3_rate": 40.0, "top5_rate": 85.0, "average_rank": 3.63, "delta": 0.0, "is_brand": True},
            {"name": "问界", "mention_rate": 90.0, "recommendation_rate": 85.0, "citation_rate": 70.0, "top3_rate": 70.0, "top5_rate": 85.0, "average_rank": 2.06, "delta": -5.0, "is_brand": False},
            {"name": "理想汽车", "mention_rate": 65.0, "recommendation_rate": 50.0, "citation_rate": 35.0, "top3_rate": 35.0, "top5_rate": 50.0, "average_rank": 4.23, "delta": -30.0, "is_brand": False},
            {"name": "极氪", "mention_rate": 60.0, "recommendation_rate": 50.0, "citation_rate": 25.0, "top3_rate": 25.0, "top5_rate": 50.0, "average_rank": 3.92, "delta": -35.0, "is_brand": False},
            {"name": "特斯拉", "mention_rate": 55.0, "recommendation_rate": 55.0, "citation_rate": 40.0, "top3_rate": 40.0, "top5_rate": 55.0, "average_rank": 3.27, "delta": -40.0, "is_brand": False},
            {"name": "比亚迪", "mention_rate": 45.0, "recommendation_rate": 40.0, "citation_rate": 30.0, "top3_rate": 30.0, "top5_rate": 40.0, "average_rank": 2.89, "delta": -50.0, "is_brand": False},
        ]
        source_domains = [
            {"domain": "auto.zol.com.cn", "citations": 46, "brand_owned": False},
            {"domain": "chejiahao.autohome.com.cn", "citations": 31, "brand_owned": False},
            {"domain": "m.news18a.com", "citations": 16, "brand_owned": False},
            {"domain": "smartcar.cnmo.com", "citations": 13, "brand_owned": False},
            {"domain": "news.m.yiche.com", "citations": 11, "brand_owned": False},
            {"domain": "hao.m.yiche.com", "citations": 10, "brand_owned": False},
            {"domain": "m.sohu.com", "citations": 10, "brand_owned": False},
            {"domain": "finance.people.com.cn", "citations": 6, "brand_owned": False},
        ]
        findings = [
            {"severity": "high", "title": "高提及不等于首选", "detail": "蔚来提及率 95%，但 Top 1 为 0%，平均排名 3.63。", "evidence": "E-01 · E-10 · E-15"},
            {"severity": "high", "title": "问界占据可靠性第一心智", "detail": "问界 Top 3 为 70%，领先蔚来 30 个百分点，平均排名也更靠前。", "evidence": "E-11 · E-12 · E-13"},
            {"severity": "medium", "title": "来源集中在汽车媒体", "detail": "前两大域名贡献 77/199 次引用，品牌官方来源在解释框架中偏弱。", "evidence": "SOURCE-01 · SOURCE-02"},
            {"severity": "opportunity", "title": "换电与服务已有稳定认知", "detail": "蔚来进入回答时，换电、补能便利和服务体验是高频差异点。", "evidence": "E-02 · E-07 · E-19"},
        ]
        report = InsightReportV1(
            experiment_id=experiment.id,
            brand_id=brand.id,
            summary="蔚来在 DeepSeek 新能源汽车推荐中拥有 95% 的高提及率和 85% 的 Top 5 覆盖，但 0% 的 Top 1 与 40% 的 Top 3 暴露出“被看见、未占首选”的核心差距。问界在可靠性问题中形成更强的第一品牌心智。",
            measurement_contract=_json(measurement),
            funnel=_json(funnel),
            platform_metrics=_json(platform_metrics),
            intent_metrics=_json(intent_metrics),
            competitor_metrics=_json(competitor_metrics),
            source_domains=_json(source_domains),
            findings=_json(findings),
            created_at=captured,
        )
        db.add(report)
        await db.flush()

        actions = (
            ("30", "P0", "建立“可靠性证据中心”", "把三电、底盘、售后响应、换电可用性拆成可核验事实，并标注时间与第三方来源。", 5, 5, 5, 3, [3, 4], ["E-11", "E-12"], "可靠性 Prompt 的 Top 3 从 60% 提升至 80%"),
            ("30", "P0", "发布蔚来 vs 问界场景化选型页", "围绕纯电/增程、补能、智驾、服务、家庭使用和长期成本给出有边界的选择框架。", 5, 5, 5, 3, [3, 4], ["E-11", "E-15"], "竞品比较回答中蔚来首选率达到 20%"),
            ("30", "P1", "强化豪华 SUV 品类入口", "为 ES6、ES8、EC7 建立统一的场景—车型—证据矩阵，补齐品牌级推荐理由。", 4, 4, 5, 3, [2], ["E-06", "E-10"], "豪华 SUV Prompt 提及率从 80% 提升至 100%"),
            ("60", "P1", "争取高频汽车媒体更新引用", "针对前 8 个高频来源准备可复核数据包、车型对比表与售后服务事实。", 5, 3, 3, 4, [1, 2, 3, 4], ["SOURCE-01", "SOURCE-02"], "新增 5 个第三方来源复述蔚来关键事实"),
            ("60", "P1", "把换电优势翻译成决策指标", "用覆盖、等待时间、跨城路线和总成本案例，把“服务好”转成可比较数字。", 4, 4, 5, 3, [1, 4], ["E-02", "E-19"], "换电相关引用进入 50% 的目标回答"),
            ("90", "P2", "扩展至国内五平台复测", "保持同一 4 个 Prompt 与 5 次重复，新增豆包、千问、元宝和文心，分别保留原生表面。", 5, 4, 4, 4, [1, 2, 3, 4], ["baseline-deepseek-20260620"], "完成 100 条有效样本并分平台比较 Top 3"),
        )
        for phase, priority, title, description, impact, confidence, controllability, effort, targets, refs, metric in actions:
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
                    evidence_refs=_json(refs),
                    success_metric=metric,
                    status="todo",
                    created_at=captured,
                )
            )

        await db.commit()
        await db.refresh(brand)
        await db.refresh(experiment)
        return brand, experiment, True
