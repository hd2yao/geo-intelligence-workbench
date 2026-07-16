from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.evidence_store import EvidenceStore


def test_evidence_store_uses_content_hash_and_deduplicates(tmp_path: Path) -> None:
    store = EvidenceStore(tmp_path / "evidence")

    first = store.put_text(
        "answer_text",
        "同一份原始回答",
        metadata={"sample_key": "sample-1", "platform": "DeepSeek"},
    )
    second = store.put_text(
        "answer_text",
        "同一份原始回答",
        metadata={"sample_key": "sample-1", "platform": "DeepSeek"},
    )

    assert first.sha256 == second.sha256
    assert first.object_path == second.object_path
    assert first.object_path.read_text(encoding="utf-8") == "同一份原始回答"
    assert len(list((tmp_path / "evidence" / "objects").rglob("*"))) == 2


def test_manifest_drops_sensitive_metadata_recursively(tmp_path: Path) -> None:
    store = EvidenceStore(tmp_path / "evidence")

    artifact = store.put_json(
        "capture_metadata",
        {"status": "valid", "answer": "可保留"},
        metadata={
            "sample_key": "sample-1",
            "cookie": "secret-cookie",
            "headers": {"Authorization": "Bearer secret", "x-request-id": "safe"},
            "localStorage": {"access_token": "secret-token"},
            "password": "secret-password",
        },
    )
    manifest = json.loads(artifact.manifest_path.read_text(encoding="utf-8"))
    serialized = json.dumps(manifest, ensure_ascii=False).casefold()

    assert "secret-cookie" not in serialized
    assert "bearer secret" not in serialized
    assert "secret-token" not in serialized
    assert "secret-password" not in serialized
    assert manifest["metadata"]["headers"] == {"x-request-id": "safe"}


def test_object_and_manifest_paths_cannot_escape_root(tmp_path: Path) -> None:
    store = EvidenceStore(tmp_path / "evidence")

    with pytest.raises(ValueError, match="证据类型"):
        store.put_text("../../outside", "forbidden")

    artifact = store.put_bytes("screenshot", b"png-bytes")
    assert artifact.object_path.resolve().is_relative_to(store.root)
    assert artifact.manifest_path.resolve().is_relative_to(store.root)


def test_raw_evidence_remains_readable_when_parser_failed(tmp_path: Path) -> None:
    store = EvidenceStore(tmp_path / "evidence")
    artifact = store.put_text(
        "raw_html",
        "<main>无法解析但必须保留</main>",
        metadata={"status": "parser_failure", "sample_key": "failed-1"},
    )

    assert store.read_bytes(artifact.sha256) == "<main>无法解析但必须保留</main>".encode()
    manifest = store.read_manifest(artifact.sha256)
    assert manifest["metadata"]["status"] == "parser_failure"
