from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from fastapi.encoders import jsonable_encoder


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.contracts import BrandInput, CaptureEnvelope, CompetitorCandidate
from app.core.diagnostic_contracts import SourceDocument
from app.services.geo_diagnostic_pipeline import run_diagnostic_pipeline
from app.services.geo_nio_research_case import SNAPSHOT
from app.services.research_diagnostic_bridge import (
    assess_research_diagnostic_coverage,
    render_research_foundation_markdown,
)


DEFAULT_FIXTURE = (
    BACKEND_ROOT / "tests" / "fixtures" / "geo_diagnostic" / "nio_public_case.json"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "output" / "diagnostic"


def _demote_headings(markdown: str) -> str:
    return "\n".join(
        f"#{line}" if line.startswith("#") else line
        for line in markdown.splitlines()
    ).rstrip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    payload = json.loads(args.fixture.read_text(encoding="utf-8"))
    captures = [CaptureEnvelope.model_validate(item) for item in payload["captures"]]
    result = run_diagnostic_pipeline(
        brand=BrandInput.model_validate(payload["brand"]),
        competitors=[
            CompetitorCandidate.model_validate(item) for item in payload["competitors"]
        ],
        captures=captures,
        source_documents=[
            SourceDocument.model_validate(item) for item in payload["source_documents"]
        ],
        retest_repetitions=5,
    )
    coverage = assess_research_diagnostic_coverage(SNAPSHOT, captures)
    report = result["report"]
    missing_signal_count = (
        coverage.demand_signal_count - coverage.explicitly_covered_signal_count
    )
    high_issues = sum(
        issue.severity in {"critical", "high"} for issue in result["issues"]
    )
    introduction = "\n".join(
        [
            "# 蔚来 GEO 端到端证据审计",
            "",
            "## 端到端结论",
            "",
            (
                f"前置研究库存达到基础研究门：{coverage.source_count} 个来源、"
                f"{coverage.fact_count} 条有来源事实、{coverage.demand_signal_count} 个需求信号、"
                f"{coverage.competitor_count} 个竞品候选。"
            ),
            (
                f"但当前 DeepSeek 的 {coverage.ai_prompt_count} 个宽泛问题仅显式覆盖 "
                f"{coverage.explicitly_covered_signal_count}/{coverage.demand_signal_count} 个需求主题；"
                f"仍有 {missing_signal_count} 个前置需求未进入锁定采样。"
                "因此这组 AI 结果只能回答品牌推荐可见性，不能代表完整购买决策问题空间。"
            ),
            (
                f"AI 诊断包含 {report.valid_sample_count}/{report.sample_count} 个有效样本、"
                f"{report.source_summary.citation_occurrence_count} 次引用观察、"
                f"{report.source_summary.unique_url_count} 个规范化页面和 {report.claim_count} 条声明；"
                f"识别 {high_issues} 个高优先级问题。"
            ),
            (
                f"当前引用来源有 {report.full_text_source_count} 个完整正文、"
                f"{report.snippet_only_source_count} 个平台可见摘要。"
                "所以声明支持度属于预诊断，不能直接跳到文章生产；应先扩展缺失 Prompt、"
                "读取高影响页面正文并完成高风险声明人工复核。"
            ),
            "",
        ]
    )
    research_markdown = render_research_foundation_markdown(SNAPSHOT, coverage).rstrip()
    diagnostic_markdown = _demote_headings(result["markdown"])
    quality_gate = "\n".join(
        [
            "## 研究到行动的质量门",
            "",
            f"1. 先把 {missing_signal_count} 个未显式覆盖的需求主题转成独立 Prompt，并锁定平台、地区、搜索开关和重复次数。",
            "2. 优先读取高影响前 20 个引用页面完整正文，保存访问状态、时间与内容哈希。",
            "3. 人工复核品牌、数字、排名、风险和比较类声明；未经复核的自动支持判断不得写入对外内容。",
            "4. 只有当事实、需求、竞品、声明和来源链完整后，才把 P0/P1 机会转成内容 Brief 与外部信源计划。",
            "5. 使用同一 Prompt 和采样合同复测；不以单次回答或页面展示完成度作为 GEO 成效。",
            "",
        ]
    )
    markdown = (
        introduction
        + research_markdown
        + "\n\n"
        + diagnostic_markdown
        + "\n\n"
        + quality_gate
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = args.output_dir / "nio-end-to-end-geo-audit.md"
    json_path = args.output_dir / "nio-end-to-end-geo-audit.json"
    markdown_path.write_text(markdown, encoding="utf-8")
    json_path.write_text(
        json.dumps(
            jsonable_encoder(
                {
                    "provenance": payload["provenance"],
                    "research_foundation": {
                        "snapshot": asdict(SNAPSHOT),
                        "coverage": coverage,
                    },
                    "diagnostic": result,
                }
            ),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        f"wrote {markdown_path} and {json_path}; "
        f"research_sources={coverage.source_count}, facts={coverage.fact_count}, "
        f"demand_coverage={coverage.explicitly_covered_signal_count}/"
        f"{coverage.demand_signal_count}, samples={report.valid_sample_count}/"
        f"{report.sample_count}"
    )


if __name__ == "__main__":
    main()
