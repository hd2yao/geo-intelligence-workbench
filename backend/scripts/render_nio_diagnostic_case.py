from __future__ import annotations

import argparse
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


DEFAULT_FIXTURE = (
    BACKEND_ROOT / "tests" / "fixtures" / "geo_diagnostic" / "nio_public_case.json"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "output" / "diagnostic"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    payload = json.loads(args.fixture.read_text(encoding="utf-8"))
    result = run_diagnostic_pipeline(
        brand=BrandInput.model_validate(payload["brand"]),
        competitors=[
            CompetitorCandidate.model_validate(item) for item in payload["competitors"]
        ],
        captures=[CaptureEnvelope.model_validate(item) for item in payload["captures"]],
        source_documents=[
            SourceDocument.model_validate(item) for item in payload["source_documents"]
        ],
        retest_repetitions=5,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = args.output_dir / "nio-source-intelligence.md"
    json_path = args.output_dir / "nio-source-intelligence.json"
    markdown_path.write_text(result["markdown"], encoding="utf-8")
    json_path.write_text(
        json.dumps(
            {
                "provenance": payload["provenance"],
                "upstream_expected": payload["expected"],
                "diagnostic": jsonable_encoder(result),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    report = result["report"]
    print(
        f"wrote {markdown_path} and {json_path}; "
        f"samples={report.valid_sample_count}/{report.sample_count}, "
        f"raw_urls={report.source_summary.unique_raw_url_count}, "
        f"canonical_pages={report.source_summary.unique_url_count}, "
        f"claims={report.claim_count}, review_queue={report.review_queue_count}"
    )


if __name__ == "__main__":
    main()

