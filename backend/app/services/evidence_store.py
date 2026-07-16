from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from typing import Any


_SAFE_KIND = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_SAFE_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_SENSITIVE_KEYS = {
    "authorization",
    "cookie",
    "cookies",
    "localstorage",
    "sessionstorage",
    "password",
    "passwd",
    "passcode",
    "apikey",
    "clientsecret",
    "accesstoken",
    "refreshtoken",
    "idtoken",
}


@dataclass(frozen=True)
class EvidenceArtifact:
    sha256: str
    kind: str
    object_path: Path
    manifest_path: Path
    size_bytes: int


def _normalized_key(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _is_sensitive_key(key: object) -> bool:
    normalized = _normalized_key(key)
    return (
        normalized in _SENSITIVE_KEYS
        or normalized.endswith("password")
        or normalized.endswith("secret")
        or normalized.endswith("token")
        or normalized.endswith("cookie")
    )


def _sanitize_metadata(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _sanitize_metadata(item)
            for key, item in value.items()
            if not _is_sensitive_key(key)
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize_metadata(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


class EvidenceStore:
    """按内容寻址的本地证据存储；不保存浏览器凭据或会话数据。"""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.objects_dir = self.root / "objects"
        self.manifests_dir = self.root / "manifests"
        self.objects_dir.mkdir(parents=True, exist_ok=True)
        self.manifests_dir.mkdir(parents=True, exist_ok=True)

    def put_text(
        self,
        kind: str,
        content: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> EvidenceArtifact:
        return self.put_bytes(
            kind,
            content.encode("utf-8"),
            metadata=metadata,
            media_type="text/plain; charset=utf-8",
        )

    def put_json(
        self,
        kind: str,
        content: Any,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> EvidenceArtifact:
        encoded = json.dumps(
            content,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return self.put_bytes(
            kind,
            encoded,
            metadata=metadata,
            media_type="application/json",
        )

    def put_bytes(
        self,
        kind: str,
        content: bytes,
        *,
        metadata: dict[str, Any] | None = None,
        media_type: str = "application/octet-stream",
    ) -> EvidenceArtifact:
        if not _SAFE_KIND.fullmatch(kind):
            raise ValueError("证据类型只能使用小写字母、数字和下划线")
        digest = sha256(content).hexdigest()
        object_path = self._object_path(digest)
        manifest_path = self._manifest_path(digest)
        object_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_once(object_path, content)

        manifest = {
            "sha256": digest,
            "kind": kind,
            "size_bytes": len(content),
            "media_type": media_type,
            "object_uri": f"evidence://sha256/{digest}",
            "metadata": _sanitize_metadata(metadata or {}),
        }
        self._write_once(
            manifest_path,
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8"),
        )
        return EvidenceArtifact(
            sha256=digest,
            kind=kind,
            object_path=object_path,
            manifest_path=manifest_path,
            size_bytes=len(content),
        )

    def read_bytes(self, digest: str) -> bytes:
        return self._object_path(digest).read_bytes()

    def read_manifest(self, digest: str) -> dict[str, Any]:
        return json.loads(self._manifest_path(digest).read_text(encoding="utf-8"))

    def _object_path(self, digest: str) -> Path:
        self._validate_digest(digest)
        return self._inside_root(self.objects_dir / digest[:2] / digest)

    def _manifest_path(self, digest: str) -> Path:
        self._validate_digest(digest)
        return self._inside_root(self.manifests_dir / f"{digest}.json")

    def _inside_root(self, path: Path) -> Path:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root):
            raise ValueError("证据路径不能逃逸存储根目录")
        return resolved

    @staticmethod
    def _validate_digest(digest: str) -> None:
        if not _SAFE_DIGEST.fullmatch(digest):
            raise ValueError("无效的 SHA-256 摘要")

    @staticmethod
    def _write_once(path: Path, content: bytes) -> None:
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
