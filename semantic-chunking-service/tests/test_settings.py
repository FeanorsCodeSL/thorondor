from pathlib import Path
from string import Template

import pytest
import yaml

from chunking.settings import load_settings, required_int_env, require_env

REPOSITORY = Path(__file__).parents[2]
PACKAGED = "thorondor_cli/templates"


def _set_embedding_config(monkeypatch, **overrides):
    values = {
        "LOG_LEVEL": "INFO",
        "CHUNKER_DEFAULT_STRATEGY_VERSION": "cluster-semantic@1",
        "EMBEDDING_ENDPOINT": "http://embedding:80",
        "EMBEDDING_MODEL": "bge",
        "EMBEDDING_API_KEY": "",
        "EMBEDDING_BATCH_SIZE": "32",
        "EMBEDDING_CONCURRENCY": "8",
        "EMBEDDING_TIMEOUT_S": "15.5",
    }
    for name, value in {**values, **overrides}.items():
        monkeypatch.setenv(name, value)


def _env_values(names):
    lines = [
        line
        for name in names
        for line in (REPOSITORY / name).read_text(encoding="utf-8").splitlines()
    ]
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def _service_environment(compose_file, service, values):
    compose = yaml.safe_load((REPOSITORY / compose_file).read_text(encoding="utf-8"))
    environment = compose["services"][service]["environment"]
    return {
        name: Template(value.replace("?}", "}")).substitute(values)
        for name, value in environment.items()
    }


def test_require_env_raises_on_blank_var(monkeypatch):
    monkeypatch.setenv("THORONDOR_TEST_REQUIRED", "   ")

    with pytest.raises(RuntimeError):
        require_env("THORONDOR_TEST_REQUIRED")


def test_require_env_returns_stripped_value(monkeypatch):
    monkeypatch.setenv("THORONDOR_TEST_REQUIRED", "  value  ")

    assert require_env("THORONDOR_TEST_REQUIRED") == "value"


def test_required_int_env_raises_when_missing(monkeypatch):
    monkeypatch.delenv("THORONDOR_TEST_INT", raising=False)

    with pytest.raises(RuntimeError):
        required_int_env("THORONDOR_TEST_INT")


def test_required_int_env_parses_explicit_value(monkeypatch):
    monkeypatch.setenv("THORONDOR_TEST_INT", "42")

    assert required_int_env("THORONDOR_TEST_INT") == 42


def test_load_settings_requires_explicit_embedding_config(monkeypatch):
    for name in (
        "LOG_LEVEL",
        "CHUNKER_DEFAULT_STRATEGY_VERSION",
        "EMBEDDING_ENDPOINT",
        "EMBEDDING_MODEL",
        "EMBEDDING_API_KEY",
        "EMBEDDING_BATCH_SIZE",
        "EMBEDDING_CONCURRENCY",
        "EMBEDDING_TIMEOUT_S",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(RuntimeError, match="LOG_LEVEL"):
        load_settings()


def test_load_settings_parses_explicit_embedding_config(monkeypatch):
    _set_embedding_config(monkeypatch)

    settings = load_settings()

    assert settings.log_level == "INFO"
    assert settings.default_strategy_version == "cluster-semantic@1"
    assert settings.embedding_endpoint == "http://embedding:80"
    assert settings.embedding_model == "bge"
    assert settings.embedding_api_key is None
    assert settings.embedding_batch_size == 32
    assert settings.embedding_concurrency == 8
    assert settings.embedding_timeout_s == 15.5


def test_embedding_concurrency_is_required(monkeypatch):
    _set_embedding_config(monkeypatch)
    monkeypatch.delenv("EMBEDDING_CONCURRENCY")

    with pytest.raises(RuntimeError, match="EMBEDDING_CONCURRENCY"):
        load_settings()


@pytest.mark.parametrize("value", ["0", "-1"])
def test_embedding_concurrency_below_one_is_refused(monkeypatch, value):
    _set_embedding_config(monkeypatch, EMBEDDING_CONCURRENCY=value)

    with pytest.raises(RuntimeError, match="EMBEDDING_CONCURRENCY"):
        load_settings()


@pytest.mark.parametrize(
    ("compose_file", "service", "env_files", "expected_concurrency"),
    [
        ("docker-compose.yml", "chunker", [".env.example"], 16),
        ("docker-compose.yml", "chunker", [".env.example", ".env.llamacpp.example"], 1),
        (
            "docker-compose.production.yml",
            "thorondor-chunker",
            [".env.example", ".env.production.example"],
            16,
        ),
        ("thorondor_cli/assets/docker-compose.yml", "chunker", [f"{PACKAGED}/env.example"], 16),
        (
            "thorondor_cli/assets/docker-compose.yml",
            "chunker",
            [f"{PACKAGED}/env.example", f"{PACKAGED}/env.llamacpp.example"],
            1,
        ),
    ],
    ids=["base", "llamacpp", "production", "packaged", "packaged-llamacpp"],
)
def test_shipped_stack_starts_the_service_with_its_embedding_limits(
    monkeypatch, compose_file, service, env_files, expected_concurrency
):
    values = _env_values(env_files)
    for name in ("EMBEDDING_CONCURRENCY", "EMBEDDING_TIMEOUT_S"):
        monkeypatch.delenv(name)
    for name, value in _service_environment(compose_file, service, values).items():
        monkeypatch.setenv(name, value)

    settings = load_settings()

    assert settings.embedding_concurrency == expected_concurrency
    assert settings.embedding_timeout_s == 30
    assert settings.embedding_timeout_s < float(values["CHUNK_TIMEOUT_S"])
