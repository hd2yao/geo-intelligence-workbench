from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import inspect
import ipaddress
import re
import socket
from typing import Any, Callable
from urllib.parse import urlsplit

import httpx

from app.core.diagnostic_contracts import SourceDocument


Resolver = Callable[..., Any]


class _VisibleTextParser(HTMLParser):
    _SKIPPED_TAGS = {"script", "style", "noscript", "template", "svg"}
    _BLOCK_TAGS = {
        "article",
        "aside",
        "blockquote",
        "br",
        "div",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "li",
        "main",
        "nav",
        "p",
        "section",
        "table",
        "td",
        "th",
        "tr",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self._title_parts: list[str] = []
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lowered = tag.lower()
        if lowered in self._SKIPPED_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if lowered == "title":
            self._in_title = True
        if lowered in self._BLOCK_TAGS:
            self._text_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in self._SKIPPED_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if lowered == "title":
            self._in_title = False
        if lowered in self._BLOCK_TAGS:
            self._text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self._title_parts.append(data)
        else:
            self._text_parts.append(data)

    @property
    def title(self) -> str:
        return _normalize_text(" ".join(self._title_parts))

    @property
    def text(self) -> str:
        return _normalize_text(" ".join(self._text_parts))


def _normalize_text(value: str) -> str:
    lines = []
    for line in value.replace("\r", "\n").split("\n"):
        normalized = re.sub(r"[\t\f\v ]+", " ", line).strip()
        if normalized:
            lines.append(normalized)
    return "\n".join(lines)


def _is_public_ip(value: str) -> bool:
    address = ipaddress.ip_address(value)
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


class PublicEvidenceFetcher:
    """Fetch a single public text page without crawling or bypassing access controls."""

    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: Resolver = socket.getaddrinfo,
        max_bytes: int = 1_000_000,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._transport = transport
        self._resolver = resolver
        self._max_bytes = max_bytes
        self._timeout_seconds = timeout_seconds

    async def _resolve(self, hostname: str, port: int) -> list[tuple]:
        if self._resolver is socket.getaddrinfo:
            return await asyncio.to_thread(
                socket.getaddrinfo,
                hostname,
                port,
                type=socket.SOCK_STREAM,
            )
        result = self._resolver(hostname, port, type=socket.SOCK_STREAM)
        if inspect.isawaitable(result):
            return await result
        return result

    async def _validate_destination(self, url: str) -> tuple[bool, str, str | None]:
        parts = urlsplit(url)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            return False, "unsafe_url", "仅允许公开 HTTP(S) 页面"
        if parts.username or parts.password:
            return False, "unsafe_url", "URL 不得包含账号信息"

        hostname = parts.hostname.rstrip(".")
        try:
            ip = ipaddress.ip_address(hostname)
        except ValueError:
            try:
                records = await self._resolve(
                    hostname,
                    parts.port or (443 if parts.scheme.lower() == "https" else 80),
                )
            except OSError as exc:
                return False, "unreachable", f"域名解析失败: {type(exc).__name__}"
            addresses = {str(record[4][0]) for record in records if record[4]}
            if not addresses or not all(_is_public_ip(address) for address in addresses):
                return False, "unsafe_url", "域名解析到非公开地址"
        else:
            if not _is_public_ip(str(ip)):
                return False, "unsafe_url", "禁止访问本机、私网或保留地址"
        return True, "pending", None

    @staticmethod
    def _fallback_scope(document: SourceDocument) -> str:
        return "visible_snippet" if document.visible_snippet else "none"

    def _degraded(
        self,
        document: SourceDocument,
        *,
        status: str,
        reason: str,
        content_type: str | None = None,
    ) -> SourceDocument:
        return document.model_copy(
            update={
                "access_status": status,
                "evidence_scope": self._fallback_scope(document),
                "content_text": "",
                "content_hash": None,
                "content_type": content_type,
                "error_reason": reason,
            }
        )

    async def fetch(self, document: SourceDocument) -> SourceDocument:
        safe, status, reason = await self._validate_destination(document.canonical_url)
        if not safe:
            return self._degraded(
                document,
                status=status,
                reason=reason or "目标不可读取",
            )

        headers = {
            "accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
            "user-agent": "GEO-Diagnostic-EvidenceFetcher/1.0",
        }
        try:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=self._timeout_seconds,
                follow_redirects=False,
            ) as client:
                async with client.stream("GET", document.canonical_url, headers=headers) as response:
                    content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                    if response.status_code in {401, 403, 407, 429}:
                        return self._degraded(
                            document,
                            status="restricted",
                            reason=f"HTTP {response.status_code}",
                            content_type=content_type or None,
                        )
                    if 300 <= response.status_code < 400:
                        return self._degraded(
                            document,
                            status="restricted",
                            reason="重定向未自动跟随，需单独验证目标地址",
                            content_type=content_type or None,
                        )
                    if response.status_code >= 400:
                        return self._degraded(
                            document,
                            status="unreachable",
                            reason=f"HTTP {response.status_code}",
                            content_type=content_type or None,
                        )
                    if content_type not in {
                        "text/html",
                        "application/xhtml+xml",
                        "text/plain",
                    }:
                        return self._degraded(
                            document,
                            status="unsupported",
                            reason=f"暂不解析内容类型 {content_type or 'unknown'}",
                            content_type=content_type or None,
                        )

                    content_length = response.headers.get("content-length")
                    if content_length and int(content_length) > self._max_bytes:
                        return self._degraded(
                            document,
                            status="too_large",
                            reason=f"正文超过 {self._max_bytes} bytes",
                            content_type=content_type,
                        )

                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > self._max_bytes:
                            return self._degraded(
                                document,
                                status="too_large",
                                reason=f"正文超过 {self._max_bytes} bytes",
                                content_type=content_type,
                            )
                    encoding = response.encoding or "utf-8"
        except (httpx.HTTPError, UnicodeError, ValueError) as exc:
            return self._degraded(
                document,
                status="unreachable",
                reason=f"读取失败: {type(exc).__name__}",
            )

        decoded = bytes(body).decode(encoding, errors="replace")
        title = document.title
        fetch_method = "http_text"
        if content_type in {"text/html", "application/xhtml+xml"}:
            parser = _VisibleTextParser()
            parser.feed(decoded)
            text = parser.text
            title = parser.title or document.title
            fetch_method = "http_html"
        else:
            text = _normalize_text(decoded)

        if not text:
            return self._degraded(
                document,
                status="unreachable",
                reason="页面没有可见正文",
                content_type=content_type,
            )
        return document.model_copy(
            update={
                "access_status": "reachable",
                "evidence_scope": "full_text",
                "content_text": text,
                "fetch_method": fetch_method,
                "retrieved_at": datetime.now(timezone.utc),
                "content_hash": sha256(text.encode("utf-8")).hexdigest(),
                "content_type": content_type,
                "error_reason": None,
                "title": title,
            }
        )
