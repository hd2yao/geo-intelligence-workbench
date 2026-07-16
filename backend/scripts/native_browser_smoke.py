from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.browser_native.contracts import BrowserJob
from app.services.browser_native.platforms.deepseek import DeepSeekConnector
from app.services.browser_native.platforms.qwen import QwenConnector
from app.services.browser_native.profile_manager import ProfileManager
from app.services.browser_native.worker import BrowserNativeWorker
from app.services.evidence_store import EvidenceStore


CONNECTORS = {"deepseek": DeepSeekConnector, "qwen": QwenConnector}
DEFAULT_PROFILE_ROOT = BACKEND_ROOT / "data" / "browser_profiles"
DEFAULT_EVIDENCE_ROOT = BACKEND_ROOT / "data" / "evidence"


async def smoke(arguments: argparse.Namespace) -> None:
    connector_class = CONNECTORS[arguments.platform]
    worker = BrowserNativeWorker(
        EvidenceStore(arguments.evidence_root),
        ProfileManager(arguments.profile_root),
    )
    job = BrowserJob(
        workspace_id=arguments.workspace,
        platform={"deepseek": "DeepSeek", "qwen": "千问"}[arguments.platform],
        platform_key=arguments.platform,
        prompt_key=arguments.prompt_key,
        prompt=arguments.prompt,
        repetition=1,
        search_requested=True,
        throttle_seconds=arguments.throttle,
        region="中国大陆",
        language="zh-CN",
    )
    capture = await worker.run(
        job,
        connector_class(timeout_seconds=arguments.timeout, headed=True),
    )
    result = capture.model_dump(mode="json", exclude={"raw_answer"})
    result["answer_preview"] = capture.raw_answer[:500]
    result["answer_characters"] = len(capture.raw_answer)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="运行一个网页原生 GEO 样本并保存证据")
    parser.add_argument("platform", choices=sorted(CONNECTORS))
    parser.add_argument("--workspace", default="default")
    parser.add_argument("--prompt-key", default="manual-smoke-1")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--throttle", type=float, default=1.5)
    parser.add_argument("--profile-root", type=Path, default=DEFAULT_PROFILE_ROOT)
    parser.add_argument("--evidence-root", type=Path, default=DEFAULT_EVIDENCE_ROOT)
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(smoke(parse_args()))
