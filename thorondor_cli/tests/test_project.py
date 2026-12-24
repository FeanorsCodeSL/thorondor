import hashlib
import json
import os

import httpx
import pytest
import respx
from thorondor_cli.envfile import read_env
from thorondor_cli.models import (
    LLAMACPP_MODEL_SHA256,
    LLAMACPP_MODEL_SOURCES,
    ensure_llamacpp_models,
)
from thorondor_cli.project import (
    MANAGED_ASSETS,
    MANAGED_MARKER,
    MANAGED_TEMPLATES,
    MANIFEST_VERSION,
    ProjectError,
    ensure_managed_project,
    missing_project_paths,
    read_managed_manifest,
    record_managed_file,
    remove_managed_project,
    resolve_project_dir,
)
from thorondor_cli.state import (
    HOST_ENDPOINTS_OVERLAY,
    ConfigAnswers,
    build_llamacpp_env_values,
    persist_env_changes,
)


def test_default_resolution_creates_managed_project(monkeypatch, tmp_path):
    managed = tmp_path / "thorondor-home"
    monkeypatch.setenv("THORONDOR_HOME", str(managed))

    project = resolve_project_dir()

    assert project.root == managed
    marker = managed / MANAGED_MARKER
    assert marker.exists()
    manifest = json.loads(marker.read_text(encoding="utf-8"))
    assert manifest["version"] == MANIFEST_VERSION
    expected_managed = sorted({*MANAGED_ASSETS.keys(), *MANAGED_TEMPLATES.keys()})
    assert manifest["managed_files"] == expected_managed
    assert read_managed_manifest(managed) == expected_managed
    assert (managed / "docker-compose.yml").exists()
    assert (managed / "docker-compose.llamacpp.yml").exists()
    assert (managed / "searxng" / "settings.yml").exists()
    assert not (managed / "searxng" / "limiter.toml").exists()
    assert not missing_project_paths(managed)
    env = read_env(managed / ".env")
    assert env["THORONDOR_ORCHESTRATOR_IMAGE"].startswith(
        "ghcr.io/feanorscodesl/thorondor-orchestrator:"
    )
    assert env["THORONDOR_SEARXNG_CONFIG_DIR"] == "./searxng"


def test_explicit_empty_project_dir_is_initialized(tmp_path):
    project_dir = tmp_path / "custom"
    project_dir.mkdir()

    project = resolve_project_dir(project_dir)

    assert project.root == project_dir
    assert (project_dir / MANAGED_MARKER).exists()
    assert ".env" in read_managed_manifest(project_dir)
    assert (project_dir / ".env").exists()


def test_ensure_managed_project_excludes_preexisting_files_and_preserves_them_on_removal(tmp_path):
    managed = tmp_path / "managed"
    managed.mkdir()
    preexisting_env = managed / ".env"
    preexisting_env.write_text("CUSTOM_KEY=keep-me\n", encoding="utf-8")
    unrelated = managed / "notes.txt"
    unrelated.write_text("user notes\n", encoding="utf-8")

    ensure_managed_project(managed)
    ensure_managed_project(managed)

    manifest = read_managed_manifest(managed)
    assert ".env" not in manifest
    assert "notes.txt" not in manifest
    assert "docker-compose.yml" in manifest
    assert preexisting_env.read_text(encoding="utf-8") == "CUSTOM_KEY=keep-me\n"

    result = remove_managed_project(managed)

    assert result.root == managed
    assert result.root_removed is False
    assert result.preserved_entries == (".env", "notes.txt")
    assert preexisting_env.read_text(encoding="utf-8") == "CUSTOM_KEY=keep-me\n"
    assert unrelated.read_text(encoding="utf-8") == "user notes\n"
    assert not (managed / "docker-compose.yml").exists()
    assert not (managed / "searxng").exists()
    assert not (managed / MANAGED_MARKER).exists()


def test_generated_overlay_and_downloaded_models_are_recorded_while_preexisting_stay_unrecorded(
    tmp_path, monkeypatch
):
    managed = tmp_path / "managed"
    managed.mkdir()
    preexisting_env = managed / ".env"
    preexisting_env.write_text("ORCHESTRATOR_PORT=8080\n", encoding="utf-8")
    ensure_managed_project(managed)

    persist_env_changes(
        managed,
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://localhost:8082",
            embedding_model="bge-m3",
            reranker_endpoint="http://localhost:8081",
            reranker_model="bge-reranker-v2-m3",
        ),
    )

    manifest_after_overlay = read_managed_manifest(managed)
    assert HOST_ENDPOINTS_OVERLAY in manifest_after_overlay
    assert ".env" not in manifest_after_overlay

    models_dir = managed / "models"
    models_dir.mkdir()
    preexisting_model = models_dir / "bge-m3.gguf"
    preexisting_model.write_bytes(b"user-supplied-embedding")
    downloaded_bytes = b"downloaded-reranker"
    monkeypatch.setitem(
        LLAMACPP_MODEL_SHA256,
        "bge-m3.gguf",
        hashlib.sha256(b"user-supplied-embedding").hexdigest(),
    )
    monkeypatch.setitem(
        LLAMACPP_MODEL_SHA256,
        "bge-reranker-v2-m3.gguf",
        hashlib.sha256(downloaded_bytes).hexdigest(),
    )
    llamacpp_values = build_llamacpp_env_values(ConfigAnswers(mode="llamacpp"))

    with respx.mock(assert_all_called=True) as router:
        router.get(LLAMACPP_MODEL_SOURCES["bge-reranker-v2-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=downloaded_bytes)
        )
        downloaded = ensure_llamacpp_models(managed, llamacpp_values)

    assert downloaded == ["bge-reranker-v2-m3.gguf"]
    manifest_after_models = read_managed_manifest(managed)
    assert "models/bge-reranker-v2-m3.gguf" in manifest_after_models
    assert "models/bge-m3.gguf" not in manifest_after_models

    result = remove_managed_project(managed)

    assert result.root_removed is False
    assert preexisting_env.exists()
    assert preexisting_model.read_bytes() == b"user-supplied-embedding"
    assert not (managed / HOST_ENDPOINTS_OVERLAY).exists()
    assert not (models_dir / "bge-reranker-v2-m3.gguf").exists()
    assert models_dir.exists()


def test_record_managed_file_validates_paths_and_leaves_unmanaged_and_legacy_untouched(tmp_path):
    unmanaged = tmp_path / "unmanaged"
    unmanaged.mkdir()
    assert record_managed_file(unmanaged, ".env") is False
    assert not (unmanaged / MANAGED_MARKER).exists()

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    legacy_marker = legacy / MANAGED_MARKER
    legacy_marker.write_text("Managed by the Thorondor CLI.\n", encoding="utf-8")
    assert record_managed_file(legacy, ".env") is False
    assert legacy_marker.read_text(encoding="utf-8") == "Managed by the Thorondor CLI.\n"

    managed = ensure_managed_project(tmp_path / "managed").root
    with pytest.raises(ProjectError):
        record_managed_file(managed, "../outside.txt")
    with pytest.raises(ProjectError):
        record_managed_file(managed, "/etc/passwd")
    with pytest.raises(ProjectError):
        record_managed_file(managed, "C:/outside.txt")
    with pytest.raises(ProjectError):
        record_managed_file(managed, MANAGED_MARKER)

    outside = tmp_path / "outside.txt"
    outside.write_text("do not record\n", encoding="utf-8")
    symlink_file = managed / "linked.txt"
    os.symlink(outside, symlink_file)
    with pytest.raises(ProjectError):
        record_managed_file(managed, "linked.txt")


@pytest.mark.parametrize(
    "marker_content",
    [
        "Managed by the Thorondor CLI.\n",
        "{not valid json",
        "[]",
        json.dumps({"version": 1, "managed_files": [".env"]}),
        json.dumps({"version": 3, "managed_files": [".env"]}),
        json.dumps({"version": True, "managed_files": [".env"]}),
        json.dumps({"version": 2, "managed_files": ".env"}),
        json.dumps({"version": 2, "managed_files": [123]}),
        json.dumps({"version": 2, "managed_files": ["../outside.txt"]}),
        json.dumps({"version": 2, "managed_files": ["searxng/../../outside.txt"]}),
        json.dumps({"version": 2, "managed_files": ["..\\outside.txt"]}),
        json.dumps({"version": 2, "managed_files": ["/tmp/outside.txt"]}),
        json.dumps({"version": 2, "managed_files": ["C:/outside.txt"]}),
        json.dumps({"version": 2, "managed_files": ["C:outside.txt"]}),
        json.dumps({"version": 2, "managed_files": ["./.env"]}),
        json.dumps({"version": 2, "managed_files": [""]}),
        json.dumps({"version": 2, "managed_files": [MANAGED_MARKER]}),
    ],
)
def test_read_managed_manifest_rejects_legacy_and_malformed_manifests(tmp_path, marker_content):
    folder = tmp_path / "project"
    folder.mkdir()
    (folder / MANAGED_MARKER).write_text(marker_content, encoding="utf-8")

    with pytest.raises(ProjectError):
        read_managed_manifest(folder)


def test_read_managed_manifest_rejects_missing_and_symlinked_marker(tmp_path):
    unmanaged = tmp_path / "unmanaged"
    unmanaged.mkdir()
    with pytest.raises(ProjectError):
        read_managed_manifest(unmanaged)

    outside_manifest = tmp_path / "outside.json"
    outside_manifest.write_text(
        json.dumps({"version": 2, "managed_files": [".env"]}),
        encoding="utf-8",
    )
    linked = tmp_path / "linked"
    linked.mkdir()
    os.symlink(outside_manifest, linked / MANAGED_MARKER)
    with pytest.raises(ProjectError):
        read_managed_manifest(linked)


def test_remove_managed_project_rejects_symlink_file_and_symlink_directory(tmp_path):
    outside_file = tmp_path / "outside.txt"
    outside_file.write_text("keep outside file\n", encoding="utf-8")
    managed_file_link = ensure_managed_project(tmp_path / "managed-file-link").root
    (managed_file_link / ".env").unlink()
    os.symlink(outside_file, managed_file_link / ".env")

    with pytest.raises(ProjectError):
        remove_managed_project(managed_file_link)

    assert outside_file.read_text(encoding="utf-8") == "keep outside file\n"
    assert (managed_file_link / "docker-compose.yml").exists()
    assert (managed_file_link / MANAGED_MARKER).exists()

    outside_dir = tmp_path / "outside-dir"
    outside_dir.mkdir()
    outside_settings = outside_dir / "settings.yml"
    outside_settings.write_text("keep outside settings\n", encoding="utf-8")
    managed_dir_link = ensure_managed_project(tmp_path / "managed-dir-link").root
    for child in list((managed_dir_link / "searxng").iterdir()):
        child.unlink()
    (managed_dir_link / "searxng").rmdir()
    os.symlink(outside_dir, managed_dir_link / "searxng", target_is_directory=True)

    with pytest.raises(ProjectError):
        remove_managed_project(managed_dir_link)

    assert outside_settings.read_text(encoding="utf-8") == "keep outside settings\n"
    assert (managed_dir_link / "docker-compose.yml").exists()
    assert (managed_dir_link / MANAGED_MARKER).exists()


def test_remove_managed_project_prunes_empty_managed_directories(tmp_path):
    managed = ensure_managed_project(tmp_path / "managed").root
    models_dir = managed / "models"
    models_dir.mkdir()
    model_file = models_dir / "bge-m3.gguf"
    model_file.write_bytes(b"gguf")
    assert record_managed_file(managed, "models/bge-m3.gguf") is True

    result = remove_managed_project(managed)

    assert result.root_removed is True
    assert result.preserved_entries == ()
    assert "models/bge-m3.gguf" in result.removed_files
    assert not managed.exists()


def test_record_managed_file_returns_false_for_symlinked_models_in_unmanaged_dir(
    tmp_path,
) -> None:
    unmanaged = tmp_path / "checkout"
    unmanaged.mkdir()
    external_models = tmp_path / "shared-models"
    external_models.mkdir()
    try:
        (unmanaged / "models").symlink_to(external_models, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"symlinks unavailable: {exc}")

    assert record_managed_file(unmanaged, "models/bge-m3.gguf") is False
    assert not (unmanaged / MANAGED_MARKER).exists()
