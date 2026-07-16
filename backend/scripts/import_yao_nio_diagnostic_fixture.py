from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.source_intelligence import canonicalize_url, domain_for_url, page_id_for_url


PROVENANCE_URL = (
    "https://github.com/yaojingang/yao-geo-skills/tree/main/skills/"
    "yao-deepseek-crawler/examples/nio-nev-deepseek-20260620"
)
PROVENANCE_COMMIT = "136eb92"


def _source_type(domain: str, publisher: str) -> str:
    value = f"{domain} {publisher}".lower()
    if "nio.cn" in value or "蔚来" == publisher:
        return "official"
    if any(token in value for token in ("gov.cn", "法院", "监管", "消协")):
        return "regulatory"
    if any(token in value for token in ("研究", "协会", "cpcaauto")):
        return "research"
    if any(token in value for token in ("zhihu", "bilibili", "weibo", "社区")):
        return "community"
    if any(token in value for token in ("zol", "autohome", "chexun", "车")):
        return "review"
    return "media"


def build_fixture(source_root: Path) -> dict:
    raw_dir = source_root / "raw"
    upstream_summary = json.loads(
        (source_root / "report-brand-company" / "summary.json").read_text(
            encoding="utf-8"
        )
    )
    brand_rows = upstream_summary["brands"]["by_brand"]
    target_row = brand_rows["蔚来"]
    competitors = [
        {
            "name": name,
            "aliases": [alias for alias in row["aliases"] if alias != name],
            "origin": "observed",
            "relationship": "direct",
            "review_status": "confirmed",
        }
        for name, row in brand_rows.items()
        if name != "蔚来"
    ]
    captures = []
    document_candidates: dict[str, dict] = {}
    for raw_path in sorted(raw_dir.glob("q??-r??.json")):
        payload = json.loads(raw_path.read_text(encoding="utf-8"))
        sample_key = raw_path.stem
        prompt_key, repetition_value = sample_key.split("-r")
        citations = []
        for item in payload["references"]["items"]:
            citations.append(
                {
                    "title": item.get("title", ""),
                    "url": item["url"],
                    "visible_snippet": item.get("summary", ""),
                    "order": int(item.get("number") or len(citations) + 1),
                }
            )
            canonical_url = canonicalize_url(item["url"])
            domain = domain_for_url(canonical_url)
            publisher = item.get("source") or domain
            candidate = {
                "page_id": page_id_for_url(canonical_url),
                "url": item["url"],
                "canonical_url": canonical_url,
                "domain": domain,
                "publisher": publisher,
                "title": item.get("title", ""),
                "source_type": _source_type(domain, publisher),
                "brand_owned": domain.endswith("nio.cn"),
                "authority_tier": (
                    "primary" if domain.endswith("nio.cn") else "secondary"
                ),
                "access_status": "pending",
                "evidence_scope": (
                    "visible_snippet" if item.get("summary", "").strip() else "metadata_only"
                ),
                "visible_snippet": item.get("summary", ""),
                "content_text": "",
                "fetch_method": "reference_import",
            }
            previous = document_candidates.get(canonical_url)
            if previous is None or len(candidate["visible_snippet"]) > len(
                previous["visible_snippet"]
            ):
                document_candidates[canonical_url] = candidate

        captures.append(
            {
                "sample_key": sample_key,
                "prompt_key": prompt_key,
                "prompt": payload["question"],
                "platform": "DeepSeek",
                "data_source": "reference_import",
                "repetition": int(repetition_value),
                "status": "valid" if payload.get("ok") else "parser_failure",
                "raw_answer": payload["answer"]["text"],
                "search_requested": bool(payload["references"].get("requested")),
                "search_observed": bool(payload["references"].get("panel_opened")),
                "citations": citations,
                "capture_uri": f"{PROVENANCE_URL}/raw/{raw_path.name}",
                "parser_version": "yao-reference-import-v1",
                "collector_version": "yao-geo-skills-public-example",
                "captured_at": payload.get("collected_at")
                or datetime.now(timezone.utc).isoformat(),
            }
        )

    return {
        "provenance": {
            "source": "yaojingang/yao-geo-skills 蔚来 DeepSeek 公开示例",
            "url": PROVENANCE_URL,
            "commit": PROVENANCE_COMMIT,
            "license": "MIT",
            "import_note": (
                "保留公开示例中的回答文本、引用标题、URL 与平台可见摘要；"
                "没有把摘要冒充完整网页正文。"
            ),
        },
        "brand": {
            "name": "蔚来",
            "aliases": [alias for alias in target_row["aliases"] if alias != "蔚来"],
            "website": "https://www.nio.cn/",
            "market": "中国大陆",
            "language": "zh-CN",
            "products": ["智能电动汽车", "换电服务"],
            "personas": ["关注高端纯电、智能化与补能效率的消费者"],
            "goals": ["诊断新能源汽车推荐可见性、引用支持和竞品信源差距"],
        },
        "competitors": competitors,
        "captures": captures,
        "source_documents": [
            document_candidates[url] for url in sorted(document_candidates)
        ],
        "expected": {
            "valid_samples": 20,
            "citation_occurrences": 199,
            "unique_urls": 78,
            "unique_domains": 32,
            "reference_target_mention_rate": 0.95,
            "reference_target_top3_rate": 0.40,
            "reference_target_top5_rate": 0.85,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    fixture = build_fixture(args.source_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(fixture, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"wrote {args.output}: {len(fixture['captures'])} samples, "
        f"{sum(len(item['citations']) for item in fixture['captures'])} citations, "
        f"{len(fixture['source_documents'])} canonical pages"
    )


if __name__ == "__main__":
    main()
