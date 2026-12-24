import copy
from pathlib import Path

import pytest

from scripts.check_compose_egress import validate
from scripts.check_compose_parity import load_compose_file, validate_files, validate_parity

ROOT = Path(__file__).resolve().parents[2]


def _config() -> dict:
    return {
        "networks": {
            "internal": {"internal": True},
            "crawl-control": {"internal": True},
            "crawl-egress": {},
            "provider-egress": {},
        },
        "services": {
            "orchestrator": {"networks": ["internal", "provider-egress", "crawl-control"]},
            "crawl4ai": {
                "image": "unclecode/crawl4ai@sha256:abc123",
                "networks": {
                    "crawl-control": None,
                    "crawl-egress": {"gw_priority": 1},
                },
                "environment": {
                    "CRAWL4AI_API_TOKEN": "token",
                    "CRAWL4AI_ALLOW_INTERNAL_URLS": "false",
                },
                "user": "appuser",
                "read_only": True,
                "cap_drop": ["ALL"],
                "security_opt": ["no-new-privileges:true"],
                "pids_limit": 2048,
                "mem_limit": "3221225472",
                "tmpfs": [
                    "/tmp",
                    "/var/lib/redis:uid=999,gid=999,mode=0700",
                    "/var/lib/crawl4ai/outputs:uid=999,gid=999,mode=0700",
                    "/home/appuser/.crawl4ai:uid=999,gid=999,mode=0700",
                    "/home/appuser/.cache/url_seeder:uid=999,gid=999,mode=0700",
                    "/home/appuser/.gunicorn:uid=999,gid=999,mode=0700",
                ],
                "healthcheck": {
                    "test": ["CMD", "curl", "-f", "http://localhost:11235/health"],
                },
            },
            "searxng": {
                "networks": ["internal", "provider-egress"],
                "healthcheck": {
                    "test": [
                        "CMD",
                        "python",
                        "-c",
                        "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz', timeout=3)",
                    ],
                },
            },
        },
    }


def _validate(config: dict) -> list[str]:
    return validate(config, "crawl4ai", "orchestrator", ["searxng"])


def test_accepts_isolated_crawl4ai_owned_egress():
    assert _validate(_config()) == []


def test_requires_direct_crawl4ai_egress():
    config = _config()
    config["services"]["crawl4ai"]["networks"] = {"crawl-control": None}

    assert _validate(config) == ["crawl4ai must have exactly one dedicated egress network"]


def test_requires_egress_as_default_gateway():
    config = _config()
    config["services"]["crawl4ai"]["networks"]["crawl-egress"] = None

    assert _validate(config) == ["crawl4ai egress network must be the default gateway"]


def test_requires_isolated_internal_control_network():
    config = _config()
    config["services"]["searxng"]["networks"].append("crawl-control")

    assert _validate(config) == [
        "crawl4ai internal control network must be shared only with orchestrator"
    ]


def test_requires_dedicated_egress_network():
    config = _config()
    config["services"]["searxng"]["networks"].append("crawl-egress")

    assert _validate(config) == ["crawl4ai egress network must not be shared with other services"]


def test_rejects_external_project_egress_network():
    config = _config()
    config["networks"]["crawl-egress"] = {"external": True}

    assert _validate(config) == ["crawl4ai egress network must be managed by this Compose project"]


def test_rejects_internal_url_escape_hatch():
    config = _config()
    config["services"]["crawl4ai"]["environment"]["CRAWL4AI_ALLOW_INTERNAL_URLS"] = "true"

    assert _validate(config) == ["crawl4ai must reject internal target URLs"]


@pytest.mark.parametrize("variable", ["HTTPS_PROXY", "CRAWL4AI_UPSTREAM_PROXY"])
def test_rejects_external_proxy_environment_variables(variable):
    config = _config()
    config["services"]["crawl4ai"]["environment"][variable] = "http://egress-proxy:8888"

    assert _validate(config) == [f"crawl4ai must not define {variable}"]


def test_requires_api_token_configuration():
    config = _config()
    del config["services"]["crawl4ai"]["environment"]["CRAWL4AI_API_TOKEN"]

    assert _validate(config) == ["crawl4ai must define CRAWL4AI_API_TOKEN"]


def test_rejects_published_crawl4ai_api_port():
    config = _config()
    config["services"]["crawl4ai"]["ports"] = ["11235:11235"]

    assert _validate(config) == ["crawl4ai API port must not be published"]


def test_requires_digest_pinned_crawl4ai_image():
    config = _config()
    config["services"]["crawl4ai"]["image"] = "unclecode/crawl4ai:0.9.2"

    assert _validate(config) == ["crawl4ai image must be pinned by digest"]


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("user", "root", "crawl4ai must run as appuser"),
        ("read_only", False, "crawl4ai root filesystem must be read-only"),
        ("cap_drop", [], "crawl4ai must drop all Linux capabilities"),
        ("security_opt", [], "crawl4ai must disable privilege escalation"),
        ("pids_limit", 512, "crawl4ai pids_limit must be 2048"),
        ("tmpfs", ["/tmp"], "crawl4ai must define every required writable tmpfs"),
    ],
)
def test_requires_upstream_container_hardening(field, value, expected):
    config = _config()
    config["services"]["crawl4ai"][field] = value

    assert _validate(config) == [expected]


@pytest.mark.parametrize("value", [None, "0", "-1"], ids=("missing", "zero", "unlimited"))
def test_requires_a_memory_limit(value):
    config = _config()
    config["services"]["crawl4ai"]["mem_limit"] = value
    if value is None:
        del config["services"]["crawl4ai"]["mem_limit"]

    assert _validate(config) == ["crawl4ai must define a memory limit"]


def test_rejects_redis_implementation_detail_healthcheck():
    config = _config()
    config["services"]["crawl4ai"]["healthcheck"]["test"] = [
        "CMD-SHELL",
        "redis-cli ping && curl -f http://localhost:11235/health",
    ]

    assert _validate(config) == ["crawl4ai healthcheck must probe only /health"]


def test_requires_passive_local_searxng_healthcheck():
    config = _config()
    config["services"]["searxng"]["healthcheck"]["test"] = [
        "CMD",
        "curl",
        "http://localhost:8080/search?q=health",
    ]

    assert _validate(config) == ["searxng healthcheck must probe only local /healthz"]


def test_requires_control_peer_to_join_non_internal_network():
    config = _config()
    config["services"]["orchestrator"]["networks"] = ["internal", "crawl-control"]

    assert _validate(config) == [
        "orchestrator must join at least one network not declared internal for DNS resolution"
    ]


def test_accepts_production_control_peer_on_external_app_network():
    config = _config()
    config["networks"]["app-network"] = {"external": True}
    config["services"]["thorondor"] = {
        "networks": ["internal", "crawl-control", "app-network"],
    }
    del config["services"]["orchestrator"]

    assert validate(config, "crawl4ai", "thorondor", ["searxng"]) == []


def test_checkout_and_packaged_compose_files_have_structural_parity():
    assert validate_files() == []


def _parity_pair() -> tuple[dict, dict]:
    return (
        load_compose_file(ROOT / "docker-compose.yml"),
        load_compose_file(ROOT / "thorondor_cli" / "assets" / "docker-compose.yml"),
    )


def test_compose_parity_rejects_environment_drift():
    checkout, packaged = _parity_pair()
    packaged["services"]["orchestrator"]["environment"]["LOG_LEVEL"] = "DEBUG"
    del packaged["services"]["orchestrator"]["environment"]["DNS_LOOKUP_TIMEOUT_S"]

    errors = validate_parity(checkout, packaged)

    assert any("services.orchestrator.environment.LOG_LEVEL" in item for item in errors)
    assert any("services.orchestrator.environment.DNS_LOOKUP_TIMEOUT_S" in item for item in errors)


def test_compose_parity_rejects_network_drift():
    checkout, packaged = _parity_pair()
    packaged["services"]["crawl4ai"]["networks"]["crawl-egress"] = {"gw_priority": 2}
    packaged["networks"]["internal"] = {"internal": False}

    errors = validate_parity(checkout, packaged)

    assert any("services.crawl4ai.networks.crawl-egress" in item for item in errors)
    assert any("networks.internal" in item for item in errors)


def test_compose_parity_rejects_volume_drift():
    checkout, packaged = _parity_pair()
    packaged["services"]["orchestrator"]["volumes"] = ["other-volume:/var/lib/thorondor"]
    packaged["services"]["searxng"]["volumes"].append("/tmp:/extra:ro")

    errors = validate_parity(checkout, packaged)

    assert any("services.orchestrator.volumes" in item for item in errors)
    assert any("services.searxng.volumes" in item for item in errors)


def test_compose_parity_rejects_healthcheck_drift():
    checkout, packaged = _parity_pair()
    packaged["services"]["searxng"]["healthcheck"]["retries"] = 9

    errors = validate_parity(checkout, packaged)

    assert any("services.searxng.healthcheck.retries" in item for item in errors)


def test_compose_parity_rejects_dependency_drift():
    checkout, packaged = _parity_pair()
    del packaged["services"]["orchestrator"]["depends_on"]["crawl4ai"]

    errors = validate_parity(checkout, packaged)

    assert any("services.orchestrator.depends_on.crawl4ai" in item for item in errors)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("user", "root"),
        ("read_only", False),
        ("cap_drop", []),
        ("cap_add", ["NET_ADMIN"]),
        ("privileged", True),
        ("security_opt", []),
        ("mem_limit", "4g"),
        ("pids_limit", 1024),
        ("tmpfs", ["/tmp"]),
    ],
)
def test_compose_parity_rejects_privilege_and_hardening_drift(field, value):
    checkout, packaged = _parity_pair()
    packaged["services"]["crawl4ai"][field] = copy.deepcopy(value)

    errors = validate_parity(checkout, packaged)

    assert any(f"services.crawl4ai.{field}" in item for item in errors)


def test_compose_parity_enforces_allowlist_rules():
    checkout, packaged = _parity_pair()
    packaged["services"]["orchestrator"]["build"] = {"context": ".", "dockerfile": "orchestrator/Dockerfile"}
    checkout["services"]["crawl4ai"]["image"] = "unclecode/crawl4ai:0.9.6"
    packaged["services"]["extra"] = {"image": "busybox@sha256:" + "0" * 64}

    errors = validate_parity(checkout, packaged)

    assert any("must not declare build" in item for item in errors)
    assert any("digest-pinned" in item for item in errors)
    assert any("services.extra" in item for item in errors)


def test_compose_parity_rejects_replacing_named_volume_with_host_bind():
    checkout = load_compose_file(ROOT / "docker-compose.yml")
    packaged = load_compose_file(ROOT / "thorondor_cli" / "assets" / "docker-compose.yml")
    packaged["services"]["orchestrator"]["volumes"] = [
        {
            "type": "bind",
            "source": "thorondor-state",
            "target": "/var/lib/thorondor",
        }
    ]

    errors = validate_parity(checkout, packaged)

    assert any("services.orchestrator.volumes" in item for item in errors)


def test_compose_parity_rejects_volume_option_drift():
    checkout = load_compose_file(ROOT / "docker-compose.yml")
    packaged = load_compose_file(ROOT / "thorondor_cli" / "assets" / "docker-compose.yml")
    packaged["services"]["orchestrator"]["volumes"] = [
        {
            "type": "volume",
            "source": "thorondor-state",
            "target": "/var/lib/thorondor",
            "volume": {"nocopy": True},
        }
    ]

    errors = validate_parity(checkout, packaged)

    assert any("services.orchestrator.volumes" in item for item in errors)
