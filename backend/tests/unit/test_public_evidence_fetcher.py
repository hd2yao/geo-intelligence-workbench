from __future__ import annotations

from hashlib import sha256
import socket

import httpx
import pytest

from app.core.diagnostic_contracts import SourceDocument
from app.services.public_evidence_fetcher import PublicEvidenceFetcher


def _document(url: str, *, snippet: str = "") -> SourceDocument:
    return SourceDocument(
        page_id="page-test",
        url=url,
        canonical_url=url,
        domain=httpx.URL(url).host,
        publisher="测试发布主体",
        title="引用标题",
        visible_snippet=snippet,
        evidence_scope="visible_snippet" if snippet else "metadata_only",
    )


def _public_resolver(*_args: object, **_kwargs: object) -> list[tuple]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


@pytest.mark.asyncio
async def test_fetcher_rejects_loopback_before_request() -> None:
    requested = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal requested
        requested = True
        return httpx.Response(200, text="不应请求")

    fetcher = PublicEvidenceFetcher(transport=httpx.MockTransport(handler))

    result = await fetcher.fetch(_document("http://127.0.0.1/private"))

    assert result.access_status == "unsafe_url"
    assert result.evidence_scope == "none"
    assert requested is False


@pytest.mark.asyncio
async def test_fetcher_extracts_visible_html_text_and_content_hash() -> None:
    html = """
    <html><head><title>蔚来换电服务说明</title><style>.x{display:none}</style></head>
    <body><main><h1>换电服务</h1><p>用户可查看公开服务说明。</p></main>
    <script>window.secret = 'ignore';</script></body></html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text=html,
            headers={"content-type": "text/html; charset=utf-8"},
            request=request,
        )

    fetcher = PublicEvidenceFetcher(
        transport=httpx.MockTransport(handler),
        resolver=_public_resolver,
    )

    result = await fetcher.fetch(_document("https://example.com/nio"))

    assert result.access_status == "reachable"
    assert result.evidence_scope == "full_text"
    assert result.fetch_method == "http_html"
    assert result.title == "蔚来换电服务说明"
    assert "换电服务" in result.content_text
    assert "用户可查看公开服务说明" in result.content_text
    assert "window.secret" not in result.content_text
    assert result.content_hash == sha256(result.content_text.encode("utf-8")).hexdigest()
    assert result.retrieved_at is not None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "content_type", "body", "expected_status"),
    [
        (403, "text/html", b"forbidden", "restricted"),
        (200, "application/pdf", b"%PDF-1.7", "unsupported"),
        (200, "text/plain", b"x" * 65, "too_large"),
    ],
)
async def test_fetcher_preserves_degraded_access_state(
    status_code: int,
    content_type: str,
    body: bytes,
    expected_status: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code,
            content=body,
            headers={"content-type": content_type},
            request=request,
        )

    fetcher = PublicEvidenceFetcher(
        transport=httpx.MockTransport(handler),
        resolver=_public_resolver,
        max_bytes=64,
    )

    result = await fetcher.fetch(
        _document("https://example.com/restricted", snippet="平台可见摘要")
    )

    assert result.access_status == expected_status
    assert result.content_text == ""
    assert result.evidence_scope == "visible_snippet"
    assert result.visible_snippet == "平台可见摘要"
