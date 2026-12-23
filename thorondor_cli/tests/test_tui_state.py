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
        ConfigAnswers(mode="bundled-models"),
        existing={"CRAWL4AI_API_KEY": "keep-crawl-key"},
    )
    assert values["CRAWL4AI_API_KEY"] == "keep-crawl-key"


def test_compose_overlays_only_for_host_local_byo_endpoints():
    assert compose_overlays(ConfigAnswers(mode="bundled-models")) == []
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


def test_write_complete_env_allows_bundled_mode(tmp_path):
    root = make_project(tmp_path)
    persist_env_changes(root, ConfigAnswers(mode="bundled-models"))
    values = read_env(root / ".env")
    assert values["EMBEDDING_ENDPOINT"] == "http://embedding:80"
    assert values["EMBEDDING_MODEL_REVISION"] == "5617a9f61b028005a4858fdac845db406aefb181"
    assert values["RERANKER_ENDPOINT"] == "http://reranker:80"
    assert values["RERANKER_MODEL_REVISION"] == "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
