from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CitationRecord,
    CompetitorCandidate,
)
from app.models import Brand, Competitor
from app.models.geo_v1 import ExperimentV1, PlatformConnector
from app.services.evidence_store import EvidenceStore
from app.services.geo_core_v1_adapter import (
    PromptSpec,
    build_v1_projection,
    persist_v1_projection,
)
from app.services.geo_nio_case import NIO_BRAND, bootstrap_nio_reference_case


DEEPSEEK_ANSWER_DIGEST = "252071ac40108df1b31a1b75e6017ca8dee54f61ec22ef0b0d95e4fbd3e10725"
DEEPSEEK_HTML_DIGEST = "ea8e7ac15ebcc814e2c27c1a635a4d7d2f1d6e114cef54bb34eca8258f1b9a37"
QWEN_CAPTURE_DIGEST = "5e5eeccaae8ab1a4b11b0a93aaa1fa576de2b6b3fe77376f3aadd39f67652c9d"
PROMPT_KEY = "nio-domestic-nev-recommendation"
DOMESTIC_BATCH_DIGESTS = (
    "948f3dcf311746dd7dbfc93d61ebb57fe9cdf316eba0ca00d7645e7aec04a405",
    QWEN_CAPTURE_DIGEST,
    "e4550b54d8bec6e7adb41162716e77785474e0fba6ead2f25109c10fd39a47d2",
    "1f6ee39586cabfc49d0a42e8a85509386dd46483e73e68dab7093b8a57431282",
    "64681f95a535a93f41965d29cf558ea1c569f7b9b84a42c7a9a29592934054f1",
    "ea6454547179bd348295ff8aad63a511f725de7589d3e511238741bb3bb3356a",
    "b34579c12bece522346944d4fe43556a27fcd3e272fe9831f8fea16357ef2ba7",
    "57723fbd0b2afb03f40083b673ea26512e330c328af5228815358136206ffef1",
    "451a2466e44846902a360c2dea37e6da6f00fc8870d2f28fb7092577ce9686ae",
)


class _ScopedDeepSeekCitationParser(HTMLParser):
    """只读取 `.ds-markdown` 回答容器内的外部链接。"""

    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.active_depth: int | None = None
        self.current_href: str | None = None
        self.current_text: list[str] = []
        self.citations: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())
        if self.active_depth is None and "ds-markdown" in classes:
            self.active_depth = self.depth
        if self.active_depth is not None and tag == "a":
            href = attributes.get("href") or ""
            if href.startswith(("http://", "https://")):
                self.current_href = href
                self.current_text = []
        self.depth += 1

    def handle_data(self, data: str) -> None:
        if self.current_href:
            self.current_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        self.depth -= 1
        if tag == "a" and self.current_href:
            title = " ".join("".join(self.current_text).split())
            self.citations.append((self.current_href, title))
            self.current_href = None
            self.current_text = []
        if self.active_depth is not None and self.depth == self.active_depth:
            self.active_depth = None


def parse_deepseek_citations(html: str) -> list[CitationRecord]:
    parser = _ScopedDeepSeekCitationParser()
    parser.feed(html)
    seen: set[str] = set()
    citations: list[CitationRecord] = []
    for url, title in parser.citations:
        if url in seen:
            continue
        seen.add(url)
        domain = urlsplit(url).hostname or "来源"
        clean_title = title if title and not title.lstrip("-").isdigit() else domain
        citations.append(
            CitationRecord(
                title=clean_title,
                url=url,
                order=len(citations) + 1,
            )
        )
    return citations


def _read_json(store: EvidenceStore, digest: str) -> dict:
    return json.loads(store.read_bytes(digest).decode("utf-8"))


def _load_capture(store: EvidenceStore, digest: str) -> CaptureEnvelope:
    capture = CaptureEnvelope.model_validate(_read_json(store, digest))
    updates = {"capture_uri": f"evidence://sha256/{digest}"}
    if capture.prompt == "新能源汽车推荐":
        updates["prompt_key"] = PROMPT_KEY
    return capture.model_copy(update=updates)


def load_domestic_calibration_captures(
    evidence_root: Path | str,
) -> list[CaptureEnvelope]:
    store = EvidenceStore(evidence_root)
    return [_load_capture(store, digest) for digest in DOMESTIC_BATCH_DIGESTS[:3]]


async def bootstrap_nio_domestic_case(
    db: AsyncSession,
    evidence_root: Path | str,
) -> tuple[Brand, ExperimentV1, bool]:
    brand, _, _ = await bootstrap_nio_reference_case(db)
    competitor_rows = (
        await db.execute(
            select(Competitor).where(Competitor.brand_id == brand.id).order_by(Competitor.id)
        )
    ).scalars().all()
    competitors = [
        CompetitorCandidate(
            name=item.name,
            aliases=json.loads(item.aliases or "[]"),
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        )
        for item in competitor_rows
    ]
    captures = load_domestic_calibration_captures(evidence_root)
    brand_input = BrandInput(
        name=brand.name,
        aliases=json.loads(brand.aliases or "[]"),
        website=brand.website,
        market=brand.target_regions or "中国大陆",
        language="zh-CN",
        products=["智能电动汽车", "高端纯电 SUV", "换电服务"],
        personas=["新能源车选购用户"],
        goals=["无品牌提示推荐可见性", "竞品位置", "来源引用"],
    )
    prompt_specs = [
        PromptSpec(
            key=PROMPT_KEY,
            text="新能源汽车推荐",
            intent="品类推荐",
            journey_stage="认知",
            rationale="观察无品牌提示下，蔚来是否自然进入候选及其平台差异。",
        )
    ]
    projection = build_v1_projection(
        brand=brand_input,
        prompt_specs=prompt_specs,
        captures=captures,
        competitors=competitors,
        demand_validated=True,
        retest_repetitions=3,
    )
    experiment, created = await persist_v1_projection(
        db,
        brand=brand,
        experiment_name="国内 AI 网页原生校准 · 真实样本",
        prompt_set_name="国内 AI 原生校准问题集",
        prompt_set_version="native-calibration-20260715",
        prompt_specs=prompt_specs,
        projection=projection,
    )
    connector_states = {
        "DeepSeek": (
            "ready",
            "已完成网页原生校准：回答、可见搜索与 10 条引用均已进入不可变证据链。",
        ),
        "通义千问": (
            "ready",
            "已完成网页原生校准：回答有效；本次未观察到可见联网引用，按原生表面如实记录。",
        ),
        "豆包": (
            "challenge_required",
            "登录态可用，但提交后触发图形人机验证；当前暂停自动采样，不绕过挑战。",
        ),
    }
    connector_rows = (
        await db.execute(
            select(PlatformConnector).where(
                PlatformConnector.name.in_(connector_states)
            )
        )
    ).scalars().all()
    for connector in connector_rows:
        connector.status, connector.note = connector_states[connector.name]
        connector.data_source = "browser_native"
    await db.commit()
    return brand, experiment, created


async def bootstrap_nio_domestic_batch_case(
    db: AsyncSession,
    evidence_root: Path | str,
) -> tuple[Brand, ExperimentV1, bool]:
    brand, _, _ = await bootstrap_nio_domestic_case(db, evidence_root)
    competitor_rows = (
        await db.execute(
            select(Competitor).where(Competitor.brand_id == brand.id).order_by(Competitor.id)
        )
    ).scalars().all()
    competitors = [
        CompetitorCandidate(
            name=item.name,
            aliases=json.loads(item.aliases or "[]"),
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        )
        for item in competitor_rows
    ]
    store = EvidenceStore(evidence_root)
    captures = [_load_capture(store, digest) for digest in DOMESTIC_BATCH_DIGESTS]
    brand_input = BrandInput(
        name=brand.name,
        aliases=json.loads(brand.aliases or "[]"),
        website=brand.website,
        market=brand.target_regions or "中国大陆",
        language="zh-CN",
        products=["智能电动汽车", "高端纯电 SUV", "换电服务"],
        personas=["新能源车选购用户"],
        goals=["无品牌提示推荐可见性", "竞品位置", "来源引用"],
    )
    prompt_specs = [
        PromptSpec(PROMPT_KEY, "新能源汽车推荐", "品类推荐", "认知", "观察无品牌提示下是否自然入选。"),
        PromptSpec("nio-domestic-luxury-suv", "豪华新能源SUV品牌推荐", "细分品类推荐", "考虑", "观察豪华 SUV 场景的推荐位置。"),
        PromptSpec("nio-domestic-reliability", "哪个新能源电车品牌更靠谱", "信任比较", "考虑", "观察可靠性叙事和竞品排序。"),
        PromptSpec("nio-domestic-final-choice", "推荐一款靠谱的新能源汽车品牌", "决策推荐", "决策", "观察最终选择建议中的品牌位置。"),
    ]
    projection = build_v1_projection(
        brand=brand_input,
        prompt_specs=prompt_specs,
        captures=captures,
        competitors=competitors,
        demand_validated=True,
        retest_repetitions=3,
    )
    projection["measurement_contract"]["limitations"].append(
        "豆包首题触发挑战后按停止条件终止，另外三个 Prompt 未执行，也未伪造成失败样本。"
    )
    experiment, created = await persist_v1_projection(
        db,
        brand=brand,
        experiment_name="国内 AI 网页原生四意图小批次 · 真实样本",
        prompt_set_name="国内 AI 四意图原生小批次",
        prompt_set_version="native-batch-20260715",
        prompt_specs=prompt_specs,
        projection=projection,
    )
    connector_states = {
        "DeepSeek": (
            "challenge_required",
            "已形成 3 条有效网页原生样本；第 4 次提交触发人机验证，当前按停止条件暂停。",
        ),
        "通义千问": (
            "ready",
            "已形成 4 条有效网页原生样本；本批次均未显示可核验引用。",
        ),
        "豆包": (
            "challenge_required",
            "首题提交触发图形人机验证；后续 Prompt 未执行，不绕过挑战。",
        ),
    }
    connector_rows = (
        await db.execute(
            select(PlatformConnector).where(PlatformConnector.name.in_(connector_states))
        )
    ).scalars().all()
    for connector in connector_rows:
        connector.status, connector.note = connector_states[connector.name]
        connector.data_source = "browser_native"
    await db.commit()
    return brand, experiment, created
