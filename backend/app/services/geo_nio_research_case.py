from __future__ import annotations

import asyncio
from datetime import datetime
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import BrandInput
from app.models import Brand
from app.services.geo_brand_research import (
    CompetitorEvidenceSpec,
    DemandSignalSpec,
    ResearchFactSpec,
    ResearchSnapshotSpec,
    ResearchSourceSpec,
    persist_research_snapshot,
)


NIO_RESEARCH_VERSION = "public-web-20260715-v3"
_LOCK = asyncio.Lock()
CAPTURED_AT = datetime(2026, 7, 15, 16, 0, 0)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


SOURCES = (
    ResearchSourceSpec(
        "nio-home", "brand_website", "official", "https://www.nio.cn/", "蔚来官方网站", "蔚来",
        "reachable", "官网集中展示车型、NIO Power、服务、NIO House 与全栈技术入口；用于确认品牌当前公开业务边界。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "nio-power", "brand_website", "official", "https://www.nio.cn/nio-power", "NIO Power", "蔚来",
        "reachable", "页面主张补能体系‘可充可换可升级’，并披露截至 2026-07-15 的换电站、充电桩和第三方充电桩数量。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "nio-service", "brand_website", "official", "https://www.nio.cn/nio-service", "NIO Service", "蔚来",
        "reachable", "页面披露一键维保、轮胎与事故协助等服务；服务套餐覆盖 20+ 用车场景，服务中心覆盖数据截至 2026-06-30。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "nio-es6", "product_page", "official", "https://www.nio.cn/es6", "全新 ES6", "蔚来",
        "reachable", "官方将 ES6 定位为‘智能电动全能 SUV’，产品页集中呈现空间、舒适、智能与性能信息。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "nio-company-profile", "company_profile", "official", "https://ir.nio.com/governance/company-profile", "NIO Inc. Company Profile", "NIO Investor Relations",
        "reachable", "投资者关系页面说明公司创立时间与 NIO、ONVO、FIREFLY 三品牌的定位分工。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "nio-annual-reports", "official_filing_index", "official", "https://ir.nio.com/financials/annual-reports", "NIO Annual Reports", "NIO Investor Relations",
        "reachable", "官方年报索引列出 2025 年年度报告，发布日期为 2026-04-10。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "nio-2025-20f", "official_filing", "official", "https://ir.nio.com/static-files/b034c744-1ff2-4aa0-8a6f-46c28cc3d3e5", "NIO 2025 Form 20-F", "NIO / SEC Filing",
        "reachable", "2025 年 Form 20-F 是公司业务、品牌组合、经营与风险陈述的正式申报文件；动态权益和财务结论需以该文件原文为准。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "jd-power-2025-nev-iqs", "industry_research", "authoritative", "https://www.jdpower.com/business/press-releases/2025-china-new-energy-vehicle-initial-quality-study-nev-iqs", "2025 China NEV Initial Quality Study", "J.D. Power",
        "reachable", "2025 中国新能源汽车新车质量研究指出，行业质量问题增加，信息娱乐系统仍是问题最集中的类别。该结论用于行业需求背景，不直接等同于蔚来车型结论。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "et5t-satisfaction-report", "market_research", "authoritative", "https://www.shujushuoche.com/uploads/20241101/1203e91e69fd0635cad17911dd05551d.pdf", "蔚来 ET5T 用户满意度报告", "数据说车",
        "reachable", "报告将极氪 001、Model Y、Model 3 等列入 ET5T 的核心比较集合，可作为竞品发现线索，不能替代当前销量或市场份额。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "es6-vs-model-y", "comparison_media", "media", "https://chejiahao.autohome.com.cn/info/12624801", "蔚来 ES6 对比特斯拉 Model Y", "汽车之家车家号",
        "reachable", "车型对比内容把 ES6 与 Model Y 置于同一购买决策中，用于确认搜索结果里的直接比较关系。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "segment-25-35-suv", "comparison_media", "media", "https://k.sina.com.cn/article_7857141524_1d452771401902d7pk.html", "25—35 万元纯电 SUV 对比", "新浪汽车",
        "reachable", "同级纯电 SUV 比较中同时出现蔚来 ES6、理想 i6、极氪 7X 与智己 LS6，提供跨品牌候选集合证据。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "et5t-vs-zeekr001", "comparison_media", "media", "https://price.pcauto.com.cn/pk/m134748-m137155.html", "蔚来 ET5T 对比极氪 001", "太平洋汽车",
        "reachable", "结构化车型对比页面将 ET5T 与极氪 001 直接比较，用于确认旅行车/轿跑细分的竞品关系。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "suv-comparison-2026", "comparison_media", "media", "https://club.autohome.com.cn/bbs/thread/488c633ff4a94e7e/115436338-1.html", "30 万级 SUV 选车比较", "汽车之家论坛",
        "reachable", "帖子把问界 M7、理想 L7、Model Y、小鹏 G6 与蔚来 ES6 放入同一 30 万级 SUV 候选集；属于社区线索，需后续持续复核。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "community-swap-scenario", "community_thread", "community", "https://club.autohome.com.cn/bbs/thread/c6f4440fe44d5a03/112279260-1.html", "家充与换电使用场景讨论", "汽车之家论坛",
        "reachable", "用户讨论集中在能否安装家充、老旧小区、长途应急、换到新旧电池、费用与站点密度等真实选择条件。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "community-swap-cost", "community_thread", "community", "https://club.autohome.com.cn/bbs/thread/d6d74bce7bef4f45/110505443-1.html", "换电费用与排队讨论", "汽车之家论坛",
        "reachable", "用户语言包含充换电费用、节假日与高速场景排队等顾虑；只作为需求信号，不作为产品事实。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "bilibili-swap-experience", "video_search", "community", "https://www.bilibili.com/video/BV1sL411Q7DK", "第 53 次换电｜换电全过程", "哔哩哔哩",
        "reachable", "公开视频标题与内容场景反映用户对换电全过程、操作时间和体验细节的持续兴趣。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "bilibili-baas-choice", "video_search", "community", "https://www.bilibili.com/video/BV1KNBiBgEyd", "买蔚来租电还是买断电池", "哔哩哔哩",
        "reachable", "视频主题直接对应 BaaS 租电与买断电池的购买决策问题。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "bilibili-long-trip", "video_search", "community", "https://www.bilibili.com/video/BV1yw4m167et", "开长途，电车真靠谱吗", "哔哩哔哩",
        "reachable", "视频主题把换电、长途补能与可靠性放在同一决策问题中，作为长途场景需求线索。", CAPTURED_AT,
    ),
    ResearchSourceSpec(
        "xiaohongshu-nio-search", "community_search", "community", "https://www.xiaohongshu.com/search_result?keyword=%E8%94%9A%E6%9D%A5%20%E6%8D%A2%E7%94%B5", "小红书：蔚来换电搜索", "小红书",
        "restricted", "本轮检索遇到登录态限制，未获取可核验帖子内容；保留为待补渠道，不计入可访问来源。", CAPTURED_AT,
    ),
)


FACTS = (
    ResearchFactSpec("company-founded", "company", "蔚来", "创立时间", "2014 年 11 月", ("nio-company-profile",), "来自公司投资者关系页面。", confidence=98),
    ResearchFactSpec("company-smart-ev", "company", "蔚来", "公司定位", "全球智能电动汽车公司", ("nio-company-profile", "nio-2025-20f"), "公司资料与正式申报文件共同支持。", confidence=96),
    ResearchFactSpec("brand-portfolio-nio", "company", "NIO 品牌", "面向人群", "高端智能电动汽车用户", ("nio-company-profile",), "品牌组合中的官方定位。", confidence=95),
    ResearchFactSpec("brand-portfolio-onvo", "company", "ONVO 乐道", "面向人群", "主流家庭用户", ("nio-company-profile",), "品牌组合中的官方定位。", confidence=95),
    ResearchFactSpec("brand-portfolio-firefly", "company", "FIREFLY 萤火虫", "面向人群", "小型高端智能电动汽车用户", ("nio-company-profile",), "品牌组合中的官方定位。", confidence=95),
    ResearchFactSpec("power-positioning", "network", "NIO Power", "体系主张", "可充、可换、可升级", ("nio-power",), "这是品牌官网主张，不代表第三方效果评价。", confidence=95, valid_at=CAPTURED_AT),
    ResearchFactSpec("swap-stations", "network", "NIO Power", "换电站数量", "3,972 座", ("nio-power",), "官网页面数据截至 2026-07-15。", confidence=98, valid_at=CAPTURED_AT),
    ResearchFactSpec("nio-chargers", "network", "NIO Power", "蔚来充电桩数量", "29,441 根", ("nio-power",), "官网页面数据截至 2026-07-15。", confidence=98, valid_at=CAPTURED_AT),
    ResearchFactSpec("third-party-chargers", "network", "NIO Power", "接入第三方充电桩数量", "1,756,907 根", ("nio-power",), "官网页面数据截至 2026-07-15。", confidence=98, valid_at=CAPTURED_AT),
    ResearchFactSpec("swap-duration-claim", "network", "NIO Power", "换电时长主张", "约 3 分钟", ("nio-power",), "官网产品主张，实际时间会受排队、站点和车辆状态影响。", confidence=90, valid_at=CAPTURED_AT),
    ResearchFactSpec("battery-buy-rent", "product", "蔚来电池", "购买方式", "买断电池或租用电池均可使用换电服务", ("nio-power",), "来自官网补能说明；具体权益与价格需按下单日期复核。", confidence=92, valid_at=CAPTURED_AT),
    ResearchFactSpec("battery-upgrade", "product", "蔚来电池", "升级能力", "支持灵活升级", ("nio-power",), "来自官网能力说明；可用规格和权益需按地区与日期复核。", confidence=90, valid_at=CAPTURED_AT),
    ResearchFactSpec("service-one-stop", "service", "NIO Service", "服务模式", "提供一站式服务", ("nio-service",), "来自官方服务页面。", confidence=95, valid_at=CAPTURED_AT),
    ResearchFactSpec("service-scenarios", "service", "NIO Service", "服务套餐覆盖", "20+ 用车场景", ("nio-service",), "来自官网服务说明。", confidence=96, valid_at=datetime(2026, 6, 30)),
    ResearchFactSpec("service-centers", "service", "NIO Service", "服务中心数量", "339 家", ("nio-service",), "官网数据截至 2026-06-30。", confidence=98, valid_at=datetime(2026, 6, 30)),
    ResearchFactSpec("service-cities", "service", "NIO Service", "覆盖城市", "186 个地级市", ("nio-service",), "官网数据截至 2026-06-30。", confidence=98, valid_at=datetime(2026, 6, 30)),
    ResearchFactSpec("remote-diagnosis", "service", "NIO Service", "诊断能力", "提供远程诊断系统", ("nio-service",), "来自官方服务页面能力描述。", confidence=94, valid_at=CAPTURED_AT),
    ResearchFactSpec("es6-positioning", "product", "全新 ES6", "产品定位", "智能电动全能 SUV", ("nio-es6",), "来自车型官方页面。", confidence=97, valid_at=CAPTURED_AT),
    ResearchFactSpec("annual-report-index", "company", "蔚来", "最新年度报告", "2025 年年度报告于 2026-04-10 发布", ("nio-annual-reports", "nio-2025-20f"), "以官方年报索引和正式申报文件为准。", confidence=98, valid_at=datetime(2026, 4, 10)),
    ResearchFactSpec("industry-infotainment-risk", "industry_context", "中国新能源汽车行业", "新车质量问题集中项", "信息娱乐系统仍是问题最集中的类别", ("jd-power-2025-nev-iqs",), "行业研究背景，不能外推为蔚来单一品牌结论。", confidence=88, valid_at=datetime(2025, 1, 1)),
)


DEMAND_SIGNALS = (
    DemandSignalSpec("demand-home-charger", "community", "家充条件", "没有固定车位或家充条件时，换电是否更值得？", "用户把住宅条件视为补能方式选择的前置变量。", "community-swap-scenario", 5),
    DemandSignalSpec("demand-old-community", "community", "老旧小区", "老旧小区装不了充电桩，日常补能怎么办？", "居住与安装限制会改变对换电站密度的要求。", "community-swap-scenario", 4),
    DemandSignalSpec("demand-long-trip", "video", "长途补能", "开长途时，换电和超充哪个更靠谱？", "长途用户关心路线覆盖、等待和异常情况。", "bilibili-long-trip", 5),
    DemandSignalSpec("demand-baas", "video", "BaaS 选择", "买蔚来到底是租电合适，还是买断电池合适？", "用户需要总成本、持有期和残值条件下的决策框架。", "bilibili-baas-choice", 5),
    DemandSignalSpec("demand-battery-condition", "community", "电池状态", "换到新旧电池会不会影响体验，电池衰减怎么理解？", "用户对共享电池状态和衰减边界存在信任需求。", "community-swap-scenario", 4),
    DemandSignalSpec("demand-swap-cost", "community", "补能成本", "换电、家充和公共充电的长期成本怎么比？", "费用不能脱离家充条件、权益和使用频率比较。", "community-swap-cost", 5),
    DemandSignalSpec("demand-holiday-queue", "community", "排队与可用性", "节假日和高速场景会不会排队，站点是否够用？", "峰值可用性是换电体验的重要反例场景。", "community-swap-cost", 5),
    DemandSignalSpec("demand-swap-process", "video", "换电体验", "真实换电全过程需要多久、要不要下车、有哪些步骤？", "用户需要可观察的流程而不是抽象卖点。", "bilibili-swap-experience", 4),
    DemandSignalSpec("demand-quality", "industry_research", "质量与可靠性", "智能座舱、车机和软件问题是否影响长期可靠性？", "行业研究显示信息娱乐系统是质量问题高发项。", "jd-power-2025-nev-iqs", 4),
    DemandSignalSpec("demand-service", "official_and_community", "售后服务", "服务中心覆盖、响应速度和异地维修能力是否足够？", "官网覆盖数据需要与实际地区和用户体验一起验证。", "nio-service", 4),
)


COMPETITORS = (
    CompetitorEvidenceSpec("特斯拉", "discovered", "direct", "confirmed", ("es6-vs-model-y", "et5t-satisfaction-report"), "ES6/ET5T 在 SUV 与轿车/旅行车决策中均与 Model Y、Model 3 形成比较。", 90, 88, 92, 70),
    CompetitorEvidenceSpec("极氪", "discovered", "direct", "confirmed", ("et5t-vs-zeekr001", "segment-25-35-suv", "et5t-satisfaction-report"), "车型对比与满意度报告均把极氪纳入同级纯电竞品。", 92, 90, 92, 82),
    CompetitorEvidenceSpec("理想汽车", "discovered", "direct", "confirmed", ("segment-25-35-suv", "suv-comparison-2026"), "同价位 SUV 选择中，纯电与增程路线共同争夺家庭用户预算。", 84, 78, 88, 65),
    CompetitorEvidenceSpec("问界", "discovered", "direct", "confirmed", ("suv-comparison-2026",), "30 万级 SUV 社区候选集与品牌可靠性讨论中形成替代关系，仍需补更多权威来源。", 75, 72, 86, 45),
    CompetitorEvidenceSpec("小鹏汽车", "discovered", "direct", "confirmed", ("suv-comparison-2026",), "小鹏 G6 与 ES6 在智能纯电 SUV 场景中形成同预算替代，当前证据以社区比较为主。", 72, 78, 82, 42),
    CompetitorEvidenceSpec("智己汽车", "discovered", "direct", "pending", ("segment-25-35-suv",), "智己 LS6 出现在 25—35 万纯电 SUV 候选集中，需要更多车型与用户证据。", 68, 74, 78, 38),
    CompetitorEvidenceSpec("奔驰", "seeded", "indirect", "pending", ("nio-company-profile",), "豪华品牌心智存在间接替代，但当前来源不足以确认具体车型重合。", 30, 62, 58, 20),
    CompetitorEvidenceSpec("奥迪", "seeded", "indirect", "pending", ("nio-company-profile",), "豪华品牌心智存在间接替代，但当前来源不足以确认具体车型重合。", 28, 60, 56, 20),
)


SNAPSHOT = ResearchSnapshotSpec(
    name="蔚来中国市场公开研究基线",
    version=NIO_RESEARCH_VERSION,
    brand_input=BrandInput(
        name="蔚来",
        aliases=["NIO", "蔚来汽车"],
        website="https://www.nio.cn/",
        market="中国大陆智能电动汽车市场",
        language="zh-CN",
        products=["豪华智能纯电 SUV", "智能电动轿车与旅行车", "可充可换可升级的补能服务"],
        personas=["关注补能效率与服务体验的中高端纯电用户", "需要家庭空间与长期用车保障的城市家庭", "没有稳定家充条件或有跨城出行需求的用户"],
        goals=["验证品类发现", "识别购买决策问题", "建立有来源的竞品边界", "形成 AI 采样前的问题基线"],
    ),
    sources=SOURCES,
    facts=FACTS,
    demand_signals=DEMAND_SIGNALS,
    competitors=COMPETITORS,
    scope={
        "market": "中国大陆",
        "language": "简体中文",
        "research_cutoff": "2026-07-15",
        "focus": ["品牌事实", "补能", "服务", "用户需求", "竞品发现", "问题宇宙"],
        "excluded": ["新增 AI 平台采样", "自动发布 Prompt", "内容分发"],
    },
    gaps=(
        {"type": "restricted_channel", "title": "小红书登录墙", "detail": "本轮未取得可核验帖子内容，渠道保持受限状态，不纳入事实或确认需求。"},
        {"type": "evidence_gap", "title": "车型级可靠性证据不足", "detail": "J.D. Power 仅提供行业背景，不能替代蔚来单车型、当前版本的质量与故障数据。"},
        {"type": "volatile_fact", "title": "价格与权益需按日期复核", "detail": "BaaS、购车权益、服务和补能价格变化较快，发布前必须重新抓取并标注有效日期。"},
    ),
)


async def _ensure_nio_brand(db: AsyncSession) -> Brand:
    brand = (await db.execute(select(Brand).where(Brand.name == "蔚来"))).scalars().first()
    if brand:
        return brand
    brand = Brand(
        name="蔚来",
        aliases=_json(["NIO", "蔚来汽车"]),
        website="https://www.nio.cn/",
        industry="智能电动汽车",
        description="面向中国大陆智能电动汽车市场的公开研究对象；事实、需求与竞品均以来源台账为准。",
        selling_points="官网主张包括智能电动车、可充可换可升级的补能体系与一站式服务；外部效果需独立证据验证。",
        target_users="关注纯电补能、智能体验、家庭空间与服务保障的用户",
        target_regions="中国大陆",
        keywords=_json(["智能电动汽车", "换电", "BaaS", "补能", "服务", "ES6", "ET5T"]),
        authority_links=_json([item.url for item in SOURCES if item.source_tier == "official"]),
        ambiguity_notes="‘蔚来/NIO’品牌、车型、NIO Power 与用户社区观点必须分开归因；品牌官网主张不等同于第三方验证。",
        created_at=CAPTURED_AT,
        updated_at=CAPTURED_AT,
    )
    db.add(brand)
    await db.flush()
    return brand


async def bootstrap_nio_research_case(db: AsyncSession):
    async with _LOCK:
        brand = await _ensure_nio_brand(db)
        run, prompt_set, created = await persist_research_snapshot(db, brand, SNAPSHOT)
        return brand, run, prompt_set, created
