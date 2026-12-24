"""Tests for the GGUF model download helper."""

from __future__ import annotations

import hashlib
import re

import httpx
import pytest
import respx
from thorondor_cli.models import (
    CHUNK_BYTES,
    LLAMACPP_MODEL_SHA256,
    LLAMACPP_MODEL_SOURCES,
    download_model,
    ensure_llamacpp_models,
    llamacpp_models_status,
    required_llamacpp_models,
)
from thorondor_cli.state import ConfigAnswers, build_llamacpp_env_values

LLAMACPP_VALUES = build_llamacpp_env_values(ConfigAnswers(mode="llamacpp"))


def _set_expected(monkeypatch, payloads):
    for filename, payload in payloads.items():
        monkeypatch.setitem(LLAMACPP_MODEL_SHA256, filename, hashlib.sha256(payload).hexdigest())


def _make_project(tmp_path):
    root = tmp_path / "thorondor"
    root.mkdir()
    (root / "searxng").mkdir()
    (root / "searxng" / "settings.yml").write_text(
        "use_default_settings: true\n", encoding="utf-8"
    )
    (root / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
    (root / "docker-compose.llamacpp.yml").write_text("services: {}\n", encoding="utf-8")
    return root


def test_required_llamacpp_models_lists_expected_filenames(tmp_path):
    root = _make_project(tmp_path)
    required = required_llamacpp_models(root, LLAMACPP_VALUES)
    names = [m.filename for m in required]
    assert names == ["bge-m3.gguf", "bge-reranker-v2-m3.gguf"]
    for model in required:
        assert model.target == root / "models" / model.filename
        assert model.url == LLAMACPP_MODEL_SOURCES[model.filename]
        assert model.sha256 == LLAMACPP_MODEL_SHA256[model.filename]
        assert re.search(r"/resolve/[0-9a-f]{40}/", model.url)
        assert re.fullmatch(r"[0-9a-f]{64}", model.sha256)
        assert "MIT" in model.license or "Apache" in model.license


def test_required_llamacpp_models_skips_already_present(tmp_path):
    root = _make_project(tmp_path)
    (root / "models").mkdir()
    (root / "models" / "bge-m3.gguf").write_bytes(b"\x00" * 8)
    required = required_llamacpp_models(root, LLAMACPP_VALUES)
    assert [m.filename for m in required] == ["bge-reranker-v2-m3.gguf"]


def test_llamacpp_models_status_splits_present_and_missing(tmp_path):
    root = _make_project(tmp_path)
    (root / "models").mkdir()
    (root / "models" / "bge-m3.gguf").write_bytes(b"\x00" * 8)
    present, missing = llamacpp_models_status(root, LLAMACPP_VALUES)
    assert [m.filename for m in present] == ["bge-m3.gguf"]
    assert [m.filename for m in missing] == ["bge-reranker-v2-m3.gguf"]


def test_ensure_llamacpp_models_writes_files_and_reports_progress(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    payload = b"GGUF\x00" * (CHUNK_BYTES // 2 + 7)
    _set_expected(monkeypatch, {filename: payload for filename in LLAMACPP_MODEL_SOURCES})
    with respx.mock(assert_all_called=True) as router:
        router.get(LLAMACPP_MODEL_SOURCES["bge-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=payload)
        )
        router.get(LLAMACPP_MODEL_SOURCES["bge-reranker-v2-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=payload)
        )
        progress: list[tuple[str, int, int | None]] = []
        downloaded = ensure_llamacpp_models(
            root, LLAMACPP_VALUES, progress=lambda *args: progress.append(args)
        )
    assert downloaded == ["bge-m3.gguf", "bge-reranker-v2-m3.gguf"]
    for filename in downloaded:
        target = root / "models" / filename
        assert target.exists()
        assert target.read_bytes() == payload
    assert progress
    assert all(name in ("bge-m3.gguf", "bge-reranker-v2-m3.gguf") for name, _, _ in progress)


def test_ensure_llamacpp_models_skips_present_files(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    (root / "models").mkdir()
    existing = root / "models" / "bge-m3.gguf"
    existing.write_bytes(b"existing")
    _set_expected(
        monkeypatch,
        {
            "bge-m3.gguf": b"existing",
            "bge-reranker-v2-m3.gguf": b"reranker",
        },
    )
    with respx.mock(assert_all_called=True) as router:
        router.get(LLAMACPP_MODEL_SOURCES["bge-reranker-v2-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=b"reranker")
        )
        downloaded = ensure_llamacpp_models(root, LLAMACPP_VALUES)
    assert downloaded == ["bge-reranker-v2-m3.gguf"]
    assert existing.read_bytes() == b"existing"
    assert (root / "models" / "bge-reranker-v2-m3.gguf").read_bytes() == b"reranker"


def test_ensure_llamacpp_models_raises_on_http_error(tmp_path):
    root = _make_project(tmp_path)
    with respx.mock(assert_all_called=True) as router:
        router.get(LLAMACPP_MODEL_SOURCES["bge-m3.gguf"]).mock(
            return_value=httpx.Response(500, text="upstream down")
        )
        with pytest.raises(httpx.HTTPStatusError):
            ensure_llamacpp_models(root, LLAMACPP_VALUES)
    assert not (root / "models" / "bge-m3.gguf").exists()


def test_ensure_llamacpp_models_writes_atomically(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    _set_expected(
        monkeypatch,
        {
            "bge-m3.gguf": b"embedding",
            "bge-reranker-v2-m3.gguf": b"reranker",
        },
    )
    with respx.mock(assert_all_called=True) as router:
        router.get(LLAMACPP_MODEL_SOURCES["bge-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=b"embedding")
        )
        router.get(LLAMACPP_MODEL_SOURCES["bge-reranker-v2-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=b"reranker")
        )
        ensure_llamacpp_models(root, LLAMACPP_VALUES)
    assert not (root / "models" / "bge-m3.gguf.part").exists()
    assert not (root / "models" / "bge-reranker-v2-m3.gguf.part").exists()


def test_download_model_rejects_checksum_mismatch_without_installing_file(tmp_path):
    target = tmp_path / "model.gguf"
    with respx.mock(assert_all_called=True) as router:
        router.get("https://models.test/model.gguf").mock(
            return_value=httpx.Response(200, content=b"wrong")
        )
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            download_model(
                "https://models.test/model.gguf",
                target,
                expected_sha256=hashlib.sha256(b"expected").hexdigest(),
            )
    assert not target.exists()
    assert not target.with_suffix(".gguf.part").exists()


def test_download_model_rejects_existing_checksum_mismatch_without_overwriting(tmp_path):
    target = tmp_path / "model.gguf"
    target.write_bytes(b"existing")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        download_model(
            "https://models.test/model.gguf",
            target,
            expected_sha256=hashlib.sha256(b"expected").hexdigest(),
        )

    assert target.read_bytes() == b"existing"


def test_ensure_llamacpp_models_succeeds_when_unmanaged_models_dir_is_symlink(
    tmp_path,
    monkeypatch,
) -> None:
    from thorondor_cli.models import LLAMACPP_MODEL_SHA256

    checkout = tmp_path / "checkout"
    checkout.mkdir()
    shared_models = tmp_path / "shared-models"
    shared_models.mkdir()
    try:
        (checkout / "models").symlink_to(shared_models, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"symlinks unavailable: {exc}")

    payload = b"gguf-bytes"
    digest = hashlib.sha256(payload).hexdigest()
    monkeypatch.setitem(LLAMACPP_MODEL_SHA256, "bge-m3.gguf", digest)
    monkeypatch.setitem(LLAMACPP_MODEL_SHA256, "bge-reranker-v2-m3.gguf", digest)
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, content=payload))
    with httpx.Client(transport=transport) as client:
        downloaded = ensure_llamacpp_models(
            checkout,
            {
                "LLAMACPP_EMBEDDING_MODEL": "/models/bge-m3.gguf",
                "LLAMACPP_RERANKER_MODEL": "/models/bge-reranker-v2-m3.gguf",
            },
            client=client,
        )

    assert downloaded == ["bge-m3.gguf", "bge-reranker-v2-m3.gguf"]
    assert (shared_models / "bge-m3.gguf").read_bytes() == payload
    assert (shared_models / "bge-reranker-v2-m3.gguf").read_bytes() == payload
