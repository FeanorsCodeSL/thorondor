import httpx
import pytest
from thorondor_cli.probe import (
    probe_embedding,
    probe_reranker,
)
from thorondor_cli.state import rewrite_host_for_docker

respx = pytest.importorskip("respx")


@respx.mock
def test_embedding_probe_maps_success_and_auth_error():
    respx.post("http://models.test/v1/embeddings").mock(return_value=httpx.Response(200, json={}))
    assert probe_embedding("http://models.test", "bge", "secret").status == "ok"

    respx.post("http://auth.test/v1/embeddings").mock(return_value=httpx.Response(401))
    result = probe_embedding("http://auth.test", "bge", "secret")
    assert result.status == "auth_error"
    assert "secret" not in result.detail


@respx.mock
def test_reranker_probe_sends_production_body_and_flags_bad_model():
    route = respx.post("http://rank.test/rerank").mock(
        return_value=httpx.Response(400, text="bad model")
    )

    result = probe_reranker("http://rank.test", "/rerank", "bad-model", "token")

    assert result.status == "model_not_found"
    assert route.calls.last.request.headers["authorization"] == "Bearer token"
    assert route.calls.last.request.read() == (
        b'{"query":"ping","documents":["ping"],"model":"bad-model"}'
    )


def test_host_rewrite_preserves_scheme_port_path_query():
    rewritten, changed = rewrite_host_for_docker("http://localhost:8082/v1?x=1")
    assert changed is True
    assert rewritten == "http://host.docker.internal:8082/v1?x=1"
    assert rewrite_host_for_docker("https://example.com:443/v1") == (
        "https://example.com:443/v1",
        False,
    )
