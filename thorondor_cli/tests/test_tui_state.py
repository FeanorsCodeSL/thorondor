import pytest
from thorondor_cli.envfile import read_env, seed_from_example
from thorondor_cli.project import ProjectError, resolve_project_dir
from thorondor_cli.state import (
    HOST_ENDPOINTS_OVERLAY,
    ConfigAnswers,
    build_env_values,
    compose_overlays,
    compute_issues,
    load_draft,
    persist_env_changes,
)


def make_project(tmp_path):
    root = tmp_path / "thorondor"
    root.mkdir()
    (root / "searxng").mkdir()
    (root / "searxng" / "settings.yml").write_text("use_default_settings: true\n", encoding="utf-8")
    (root / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
    (root / "docker-compose.llamacpp.yml").write_text("services: {}\n", encoding="utf-8")
    return root


def test_project_validation_rejects_missing_compose(tmp_path):
    (tmp_path / "unrelated.txt").write_text("not thorondor\n", encoding="utf-8")
    with pytest.raises(ProjectError):
        resolve_project_dir(tmp_path)


def test_load_draft_tolerates_missing_partial_and_malformed_env(tmp_path):
    root = make_project(tmp_path)
    missing = load_draft(root)
    assert missing.env
    assert missing.env_exists is False

    (root / ".env").write_text("ORCHESTRATOR_PORT=not-a-port\n", encoding="utf-8")
    partial = load_draft(root)
    assert "ORCHESTRATOR_PORT" in partial.invalid_values
    assert partial.missing_env_keys
    assert compute_issues(partial, {})


def test_embedding_concurrency_that_is_no_integer_is_an_issue(tmp_path):
    root = make_project(tmp_path)
    (root / ".env").write_text("EMBEDDING_CONCURRENCY=many\n", encoding="utf-8")

    issues = compute_issues(load_draft(root), {})

    assert "EMBEDDING_CONCURRENCY has an invalid value" in [issue.label for issue in issues]


def test_build_env_values_is_complete_and_rewrites_host_endpoint():
    values = build_env_values(
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://localhost:8082",
            embedding_model="bge",
            reranker_endpoint="http://127.0.0.1:8081",
            reranker_model="rank",
        )
    )
    assert set(seed_from_example()) <= set(values)
    assert values["EMBEDDING_ENDPOINT"] == "http://host.docker.internal:8082"
    assert values["RERANKER_ENDPOINT"] == "http://host.docker.internal:8081"
    assert values["SEARXNG_SECRET"]
    assert values["CRAWL4AI_API_KEY"]


def test_build_env_values_preserves_existing_crawl4ai_api_key():
    values = build_env_values(
        ConfigAnswers(mode="llamacpp"),
        existing={"CRAWL4AI_API_KEY": "keep-crawl-key"},
    )
    assert values["CRAWL4AI_API_KEY"] == "keep-crawl-key"


def test_compose_overlays_only_for_host_local_byo_endpoints():
    assert compose_overlays(ConfigAnswers(mode="llamacpp")) == []
    assert (
        compose_overlays(
            ConfigAnswers(
                mode="byo",
                embedding_endpoint="http://example.com:8082",
                reranker_endpoint="http://example.com:8081",
            )
        )
        == []
    )
    assert compose_overlays(
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://localhost:8082",
            reranker_endpoint="http://example.com:8081",
        )
    ) == [HOST_ENDPOINTS_OVERLAY]
    assert compose_overlays(
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://example.com:8082",
            reranker_endpoint="http://127.0.0.1:8081",
        )
    ) == [HOST_ENDPOINTS_OVERLAY]


def test_persist_byo_writes_complete_env_and_host_overlay(tmp_path):
    root = make_project(tmp_path)
    draft = persist_env_changes(
        root,
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://localhost:8082",
            embedding_model="bge",
            reranker_endpoint="http://localhost:8081",
            reranker_model="rank",
        ),
    )
    values = read_env(root / ".env")
    assert set(seed_from_example()) <= set(values)
    assert draft.overlay_needed is True
    assert draft.host_rewritten is True
    overlay = (root / HOST_ENDPOINTS_OVERLAY).read_text(encoding="utf-8")
    assert "orchestrator:" in overlay
    assert "host.docker.internal:host-gateway" in overlay
    assert "chunker:" not in overlay
    assert "egress" not in overlay


def test_persist_remote_byo_omits_host_overlay(tmp_path):
    root = make_project(tmp_path)
    draft = persist_env_changes(
        root,
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://embed.example:8082",
            embedding_model="bge",
            reranker_endpoint="http://rerank.example:8081",
            reranker_model="rank",
        ),
    )
    assert draft.overlay_needed is False
    assert draft.host_rewritten is False
    assert not (root / HOST_ENDPOINTS_OVERLAY).exists()


def test_llamacpp_missing_gguf_does_not_write_half_valid_env(tmp_path):
    root = make_project(tmp_path)
    with pytest.raises(ValueError):
        persist_env_changes(root, ConfigAnswers(mode="llamacpp"))
    assert not (root / ".env").exists()


def test_write_complete_env_allows_llamacpp_mode_when_models_exist(tmp_path):
    root = make_project(tmp_path)
    (root / "models").mkdir()
    (root / "models" / "bge-m3.gguf").write_bytes(b"gguf")
    (root / "models" / "bge-reranker-v2-m3.gguf").write_bytes(b"gguf")

    draft = persist_env_changes(root, ConfigAnswers(mode="llamacpp"))
    values = read_env(root / ".env")

    assert draft.mode == "llamacpp"
    assert draft.profile == "llamacpp-models"
    assert values["EMBEDDING_ENDPOINT"] == "http://embedding:8080"
    assert values["EMBEDDING_MODEL"] == "bge-m3"
    assert values["RERANKER_ENDPOINT"] == "http://reranker:8080"
    assert values["RERANKER_MODEL"] == "bge-reranker-v2-m3"
    assert values["RERANKER_PATH"] == "/reranking"
    assert "EMBEDDING_MODEL_REVISION" not in values
    assert "RERANKER_MODEL_REVISION" not in values


@pytest.mark.parametrize(
    ("filename", "content", "expected_token"),
    [
        (
            "docker-compose.yml",
            "services:\n  chunker:\n    image: example/chunker:0.1.0\n",
            "chunker",
        ),
        (
            "docker-compose.yml",
            "services:\n  egress-proxy:\n    image: example/proxy:0.1.0\n",
            "egress-proxy",
        ),
        (
            "docker-compose.yml",
            "services:\n  embedding:\n    profiles: [\"bundled-models\"]\n",
            "bundled-models",
        ),
        (
            "docker-compose.yml",
            "services:\n  embedding:\n    image: \"${THORONDOR_TEI_IMAGE}\"\n",
            "THORONDOR_TEI_IMAGE",
        ),
        (
            "docker-compose.host-endpoints.yml",
            "services:\n  chunker:\n    extra_hosts:\n"
            "      - \"host.docker.internal:host-gateway\"\n",
            "chunker",
        ),
        (
            ".env",
            "THORONDOR_TEI_IMAGE=ghcr.io/huggingface/text-embeddings-inference@sha256:abc\n",
            "THORONDOR_TEI_IMAGE",
        ),
    ],
)
def test_compute_issues_flags_legacy_project_files_without_modifying_them(
    tmp_path, filename, content, expected_token
):
    root = make_project(tmp_path)
    target = root / filename
    target.write_text(content, encoding="utf-8")
    before = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }

    draft = load_draft(root)
    issues = compute_issues(draft, {})

    after = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }
    assert after == before
    assert expected_token in draft.legacy_references
    manual_issues = [
        issue
        for issue in issues
        if issue.action == "Manual repair" and issue.severity == "error"
    ]
    assert manual_issues
    assert any(
        expected_token in issue.label and "docs/specification/deployment/upgrades.md" in issue.label
        for issue in manual_issues
    )


def test_compute_issues_reports_no_legacy_error_for_modern_project(tmp_path):
    root = make_project(tmp_path)
    draft = load_draft(root)
    issues = compute_issues(draft, {})

    assert draft.legacy_references == []
    assert not any("upgrades.md" in issue.label for issue in issues)
