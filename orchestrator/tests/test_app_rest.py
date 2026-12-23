import anyio
import asyncio
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
import httpx
import ipaddress
import pytest
import time

import orchestrator.app as appmod
from orchestrator import fakes
import orchestrator.url_safety as url_safety
from orchestrator.tests.crawl4ai_stub import StubbedCrawl4ai, stubbed_extractor
from orchestrator.types import DiscoveryOutcome, DiscoveryResult, Page


def test_search_happy_path(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)

    body = client.post("/search", json={"query": "x"}).json()

    assert body["passages"]
    assert body["citations"]
    assert body["stats"]
    assert body["schema_version"] == "thorondor.search.v1"
    passage = body["passages"][0]
    citation = body["citations"][0]
    assert passage["verbatim"] is True
    assert passage["document_id"] == citation["document_id"]
    assert passage["evidence_id"] == citation["evidence_spans"][0]["evidence_id"]
    assert citation["metadata"]["title"]["source"] == "fetch_title"


def test_search_exposes_publication_modification_sources_and_conflicts(monkeypatch):
    class PublishedDiscovery(fakes.FakeDiscovery):
        async def search(self, _query, _sources, _freshness=None):
            return DiscoveryOutcome(
                [
                    DiscoveryResult(
                        "Discovered",
                        "https://a.test/article",
                        "snippet",
                        "fixture",
                        1.0,
                        published_at="2026-08-04T08:00:00Z",
                    )
                ],
                [],
            )

    class MetadataExtractor:
        async def extract(self, urls):
            html = """
            <html lang="en"><head>
              <title>Evidence title</title>
              <script type="application/ld+json">
                {"datePublished":"2026-08-04T10:15:00+02:00","dateModified":"2026-08-05T11:30:00+02:00"}
              </script>
            </head></html>
            """
            return [Page(urls[0], "Fetched", "# Heading\n\nEvidence body.", html=html)]

    monkeypatch.setattr(
        appmod,
        "deps",
        fakes.deps(discovery=PublishedDiscovery(), extractor=MetadataExtractor()),
    )

    body = TestClient(appmod.app).post("/search", json={"query": "x"}).json()
    citation = body["citations"][0]

    assert citation["published"] == "2026-08-04T08:15:00Z"
    assert citation["modified_at"] == "2026-08-05T09:30:00Z"
    assert citation["metadata"]["published_at"]["source"] == "json_ld"
    assert citation["metadata"]["modified_at"]["source"] == "json_ld"
    conflicts = {item["field"]: item for item in citation["metadata"]["conflicts"]}
    assert {candidate["source"] for candidate in conflicts["published_at"]["candidates"]} == {
        "json_ld",
        "discovery",
    }


def test_search_returns_request_id_header(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)

    response = client.post("/search", json={"query": "x"}, headers={"X-Request-ID": "req-123"})

    assert response.headers["X-Request-ID"] == "req-123"


def test_v1_search_alias_matches_legacy_path(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)

    legacy = client.post("/search", json={"query": "x"}).json()
    versioned = client.post("/v1/search", json={"query": "x"}).json()

    for response in (legacy, versioned):
        response["stats"]["elapsed_ms"] = 0
        for attempt in response["stats"]["subquery_diagnostics"]:
            attempt["elapsed_ms"] = 0
    assert versioned == legacy


def test_search_includes_raw_markdown(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)

    body = client.post("/search", json={"query": "x", "include_raw_markdown": True}).json()

    assert body["raw_markdown"]
    raw = body["raw_markdown"][0]
    citation = next(item for item in body["citations"] if item["id"] == raw["citation_id"])
    passage = next(item for item in body["passages"] if item["citation_id"] == raw["citation_id"])
    assert raw["document_id"] == citation["document_id"] == passage["document_id"]
    assert raw["cleaned_markdown"][passage["start_index"]:passage["end_index"]] == passage["text"]


def test_dependency_outage_maps_to_503(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps(discovery=fakes.DownDiscovery()))
    client = TestClient(appmod.app)

    r = client.post("/search", json={"query": "x"})

    assert r.status_code == 503
    assert r.json()["detail"] == {"dependency": "searxng", "reason": "searxng_unavailable"}


def test_missing_query_is_422(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)
    assert client.post("/search", json={}).status_code == 422


def test_invalid_bounds_are_422_before_fanout(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps(discovery=fakes.DownDiscovery()))
    client = TestClient(appmod.app)

    assert client.post("/search", json={"query": "x", "max_urls": 999}).status_code == 422


def test_health_is_process_only(monkeypatch):
    def fail_on_access():
        raise AssertionError("health accessed runtime dependencies")

    monkeypatch.setattr(appmod, "get_settings", fail_on_access)
    monkeypatch.setattr(appmod, "get_deps", fail_on_access)
    client = TestClient(appmod.app)

    for _ in range(3):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_health_stays_responsive_while_url_safety_dns_is_slow(monkeypatch):
    policy = url_safety.UrlSafetyPolicy(
        blocked_ip_categories={
            "loopback",
            "link_local",
            "private",
            "reserved",
            "multicast",
            "unspecified",
        },
        blocked_special_ips={
            ipaddress.ip_address("169.254.169.254"),
            ipaddress.ip_address("fd00:ec2::254"),
        },
        nat64_networks=[ipaddress.ip_network("64:ff9b::/96")],
        six_to_four_networks=[ipaddress.ip_network("2002::/16")],
        ipv4_compat_networks=[ipaddress.ip_network("::/96")],
        dns_lookup_timeout_s=5.0,
    )

    def slow_resolver(_host):
        time.sleep(0.2)
        return [ipaddress.ip_address("93.184.216.34")]

    monkeypatch.setattr(url_safety, "resolve_host_ips", slow_resolver)

    async def exercise():
        started = time.perf_counter()
        safety_task = asyncio.create_task(url_safety.is_safe_crawl_url_async("https://slow.example", policy))
        await asyncio.sleep(0)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=appmod.app),
            base_url="http://testserver",
        ) as client:
            response = await client.get("/health")
        elapsed = time.perf_counter() - started
        return response, elapsed, await safety_task

    response, elapsed, is_safe = anyio.run(exercise)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert elapsed < 0.1
    assert is_safe is True


def test_legacy_health_routes_are_not_exposed():
    client = TestClient(appmod.app)

    assert client.get("/livez").status_code == 404
    assert client.get("/healthz").status_code == 404


def test_docker_healthcheck_targets_health_only():
    dockerfile = (Path(__file__).parents[1] / "Dockerfile").read_text(encoding="utf-8")

    assert "http://localhost:8080/health" in dockerfile
    assert "/livez" not in dockerfile
    assert "/healthz" not in dockerfile


def test_v1_fetch_returns_typed_outcome(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())

    response = TestClient(appmod.app).post(
        "/v1/fetch",
        json={"urls": ["https://a.test/article"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "thorondor.fetch.v1"
    assert body["results"][0]["outcome"] == "content"
    assert body["results"][0]["trust"] == "untrusted"
    assert body["stats"] == {
        "requested": 1,
        "succeeded": 1,
        "failed": 0,
        "outcomes": [{"outcome": "content", "count": 1}],
        "elapsed_ms": body["stats"]["elapsed_ms"],
    }


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/v1/crawl/jobs", {"url": "https://a.test/article"}),
        ("GET", "/v1/crawl/jobs/0123456789abcdef0123456789abcdef", None),
        ("GET", "/v1/crawl/jobs/0123456789abcdef0123456789abcdef/results", None),
        ("POST", "/v1/crawl/jobs/0123456789abcdef0123456789abcdef/cancel", None),
    ],
)
def test_crawl_job_routes_return_404(monkeypatch, method, path, body):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)

    response = client.request(method, path, json=body)

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/v1/search", {"query": "x", "decompose": True}),
        ("/search", {"query": "x", "decompose": False}),
        ("/v1/fetch", {"urls": ["https://a.test/article"], "structured_formats": ["links"]}),
        (
            "/v1/fetch",
            {
                "urls": ["https://a.test/article"],
                "extraction_schema": {"type": "object", "properties": {}},
            },
        ),
        ("/v1/fetch", {"urls": ["https://a.test/article"], "force_refresh": True}),
        ("/v1/fetch", {"urls": ["https://a.test/article"], "stale_while_revalidate": True}),
        (
            "/v1/fetch",
            {
                "urls": ["https://a.test/article"],
                "watch": {"target": {"css": "#price"}, "desired": {"text": "in stock"}},
            },
        ),
        ("/v1/crawl", {"url": "https://a.test/article", "structured_formats": ["links"]}),
        (
            "/v1/crawl",
            {
                "url": "https://a.test/article",
                "extraction_schema": {"type": "object", "properties": {}},
            },
        ),
        ("/v1/map", {"url": "https://a.test/article", "unexpected_field": True}),
    ],
)
def test_removed_and_unknown_request_arguments_return_422(monkeypatch, path, payload):
    monkeypatch.setattr(appmod, "deps", fakes.deps())

    response = TestClient(appmod.app).post(path, json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        (
            "/v1/fetch",
            {"urls": ["https://a.test/article"], "capabilities": ["markdown", "markdown"]},
        ),
        (
            "/v1/crawl",
            {"url": "https://a.test/article", "capabilities": ["markdown", "markdown"]},
        ),
    ],
)
def test_duplicate_capabilities_return_422(monkeypatch, path, payload):
    monkeypatch.setattr(appmod, "deps", fakes.deps())

    response = TestClient(appmod.app).post(path, json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("path", "schema_version"),
    [
        ("/v1/map", "thorondor.map.v1"),
        ("/v1/crawl", "thorondor.crawl.v1"),
    ],
)
def test_site_routes_return_bounded_typed_contracts(monkeypatch, path, schema_version):
    monkeypatch.setattr(appmod, "deps", fakes.deps())

    response = TestClient(appmod.app).post(
        path,
        json={
            "url": "https://a.test/article",
            "sitemap": "skip",
            "max_pages": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == schema_version
    assert body["requested_url"] == "https://a.test/article"
    assert body["urls"][0]["states"][-1] == "fetched"
    assert body["urls"][0]["trust"] == "untrusted"
    if path.endswith("crawl"):
        assert body["results"][0]["outcome"] == "content"


RESULT_FIELDS = """
    capabilities content_type elapsed_ms final_url links markdown metadata
    outcome provenance raw_html requested_url response_headers retrieval_method retryable
    status_code title trust
""".split()
URL_FIELDS = "depth modified_at priority provenance reason sources states trust url".split()
FETCH_STATS_FIELDS = """
    elapsed_ms failed outcomes requested succeeded
""".split()
SITE_STATS_FIELDS = """
    admitted cancelled discovered discovery_limit_omitted elapsed_ms failed fetch_outcomes fetched
    filtered non_http_urls_skipped omitted pages_failed pages_succeeded queued
    response_budget_omitted results_omitted robots_documents_attempted robots_source robots_state
    sitemap_documents sitemap_documents_attempted sitemap_entries sitemap_truncated source_counts
""".split()
SITE_FIELDS = """
    effective_origin effective_url outcome requested_origin requested_url schema_version stats urls
    warnings
""".split()


@pytest.mark.parametrize(
    ("path", "request_json", "fields", "stats_fields"),
    [
        (
            "/v1/fetch",
            {"urls": ["https://a.test/article"]},
            ["results", "schema_version", "stats"],
            FETCH_STATS_FIELDS,
        ),
        (
            "/v1/map",
            {"url": "https://a.test/article", "sitemap": "skip"},
            SITE_FIELDS,
            SITE_STATS_FIELDS,
        ),
        (
            "/v1/crawl",
            {"url": "https://a.test/article", "sitemap": "skip"},
            sorted([*SITE_FIELDS, "results"]),
            SITE_STATS_FIELDS,
        ),
    ],
    ids=("fetch", "map", "crawl"),
)
def test_page_answers_keep_their_fields(
    monkeypatch, path, request_json, fields, stats_fields
):
    monkeypatch.setattr(
        appmod, "deps", fakes.deps(extractor=stubbed_extractor(StubbedCrawl4ai()))
    )

    body = TestClient(appmod.app).post(path, json=request_json).json()

    assert sorted(body) == fields
    assert sorted(body["stats"]) == stats_fields
    assert [sorted(result) for result in body.get("results", [])] == (
        [RESULT_FIELDS] if "results" in fields else []
    )
    assert [sorted(record) for record in body.get("urls", [])] == (
        [URL_FIELDS] if "urls" in fields else []
    )


def test_oversized_request_body_returns_413_before_validation(monkeypatch):
    deps = fakes.deps()
    deps.resource_policy = appmod.ResourcePolicy(
        **(deps.resource_policy.__dict__ | {"max_request_body_bytes": 32})
    )
    deps.admission = appmod.RuntimeAdmission(deps.resource_policy)
    monkeypatch.setattr(appmod, "deps", deps)

    response = TestClient(appmod.app).post(
        "/v1/search",
        content=b'{"query":"' + (b"x" * 64) + b'"}',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["detail"] == {
        "reason": "request_body_too_large",
        "max_bytes": 32,
    }


def test_invalid_content_length_uses_actual_body_size(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())

    response = TestClient(appmod.app).post(
        "/v1/search",
        content=b'{"query":"x"}',
        headers={"Content-Type": "application/json", "Content-Length": "invalid"},
    )

    assert response.status_code == 200
    assert response.json()["passages"]


def test_capacity_returns_429_with_retry_after_and_health_remains_available(monkeypatch):
    deps = fakes.deps(
        resource_policy=appmod.ResourcePolicy(
            max_inflight_searches=1,
            admission_wait_s=0.001,
        )
    )
    monkeypatch.setattr(appmod, "deps", deps)

    async def exercise():
        async with deps.admission.search_slot():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=appmod.app),
                base_url="http://testserver",
            ) as client:
                rejected = await client.post("/v1/search", json={"query": "x"})
                health = await client.get("/health")
        return rejected, health

    rejected, health = anyio.run(exercise)

    assert rejected.status_code == 429
    assert rejected.headers["Retry-After"] == "1"
    assert rejected.json()["detail"] == {
        "reason": "capacity_unavailable",
        "route": "search",
    }
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}


def test_search_route_deadline_returns_closed_504(monkeypatch):
    class BlockingDiscovery(fakes.FakeDiscovery):
        async def search(self, _subquery, _sources, _freshness=None):
            await asyncio.Event().wait()

    policy = appmod.ResourcePolicy(search_route_deadline_s=0.01)
    monkeypatch.setattr(
        appmod,
        "deps",
        fakes.deps(discovery=BlockingDiscovery(), resource_policy=policy),
    )

    response = TestClient(appmod.app).post("/v1/search", json={"query": "x"})

    assert response.status_code == 504
    assert response.json()["detail"] == {
        "reason": "deadline_cancelled",
        "route": "search",
    }


def test_caller_cancellation_stops_underlying_operation():
    started = asyncio.Event()
    cancelled = asyncio.Event()

    class ConnectedRequest:
        async def is_disconnected(self):
            await asyncio.sleep(0)
            return False

    async def operation():
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    async def exercise():
        task = asyncio.create_task(
            appmod._run_http_operation(ConnectedRequest(), operation())
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert cancelled.is_set()

    anyio.run(exercise)


def test_client_disconnect_stops_underlying_operation():
    started = asyncio.Event()
    cancelled = asyncio.Event()

    class DisconnectedRequest:
        async def is_disconnected(self):
            await started.wait()
            return True

    async def operation():
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    async def exercise():
        with pytest.raises(appmod.HTTPException) as exc_info:
            await appmod._run_http_operation(
                DisconnectedRequest(),
                operation(),
            )
        assert exc_info.value.status_code == 499
        assert exc_info.value.detail == {"reason": "client_disconnected"}
        assert cancelled.is_set()

    anyio.run(exercise)


def test_response_body_limit_returns_closed_error(monkeypatch):
    policy = appmod.ResourcePolicy(
        max_response_body_bytes=128,
        max_content_bytes=128,
    )
    monkeypatch.setattr(
        appmod,
        "deps",
        fakes.deps(resource_policy=policy),
    )

    response = TestClient(appmod.app).post("/v1/search", json={"query": "x"})

    assert response.status_code == 500
    assert response.json()["detail"] == {"reason": "response_body_too_large"}


def test_response_body_limit_accepts_exact_utf8_bytes_and_rejects_one_byte_over(monkeypatch):
    monkeypatch.setattr(time, "perf_counter", lambda: 0.0)
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    client = TestClient(appmod.app)
    baseline = client.post("/v1/search", json={"query": "東京 café"})
    assert baseline.status_code == 200
    exact_bytes = len(baseline.content)

    monkeypatch.setattr(
        appmod,
        "deps",
        fakes.deps(
            resource_policy=appmod.ResourcePolicy(
                max_response_body_bytes=exact_bytes,
                max_content_bytes=min(exact_bytes, 262144),
            )
        ),
    )
    accepted = client.post("/v1/search", json={"query": "東京 café"})
    assert accepted.status_code == 200
    assert accepted.content == baseline.content

    monkeypatch.setattr(
        appmod,
        "deps",
        fakes.deps(
            resource_policy=appmod.ResourcePolicy(
                max_response_body_bytes=exact_bytes - 1,
                max_content_bytes=min(exact_bytes - 1, 262144),
            )
        ),
    )
    rejected = client.post("/v1/search", json={"query": "東京 café"})
    assert rejected.status_code == 500
    assert rejected.json()["detail"] == {"reason": "response_body_too_large"}


@pytest.mark.parametrize(
    ("path", "payload", "response_cls", "utf8_marker"),
    [
        ("/v1/search", {"query": "東京 café"}, appmod.SearchResponse, "東京 café"),
        ("/search", {"query": "東京 café"}, appmod.SearchResponse, "東京 café"),
        ("/v1/fetch", {"urls": ["https://a.test/東京"]}, appmod.FetchResponse, "東京"),
        (
            "/v1/map",
            {"url": "https://a.test/東京", "sitemap": "skip", "max_pages": 1},
            appmod.MapResponse,
            "東京",
        ),
        (
            "/v1/crawl",
            {"url": "https://a.test/東京", "sitemap": "skip", "max_pages": 1},
            appmod.CrawlResponse,
            "東京",
        ),
    ],
)
def test_rest_post_routes_serialize_response_once_and_emit_utf8(
    monkeypatch, path, payload, response_cls, utf8_marker
):
    monkeypatch.setattr(appmod, "deps", fakes.deps())
    dump_json_calls = 0
    validate_calls = 0
    original_dump_json = response_cls.model_dump_json
    original_validate = response_cls.model_validate.__func__

    def counting_dump_json(self, *args, **kwargs):
        nonlocal dump_json_calls
        dump_json_calls += 1
        return original_dump_json(self, *args, **kwargs)

    @classmethod
    def counting_validate(cls, *args, **kwargs):
        nonlocal validate_calls
        validate_calls += 1
        return original_validate(cls, *args, **kwargs)

    monkeypatch.setattr(response_cls, "model_dump_json", counting_dump_json)
    monkeypatch.setattr(response_cls, "model_validate", counting_validate)

    response = TestClient(appmod.app).post(path, json=payload)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert dump_json_calls == 1
    assert validate_calls == 0
    assert utf8_marker.encode("utf-8") in response.content
    assert "\\u6771" not in response.text


def test_openapi_documents_shared_transport_errors_and_fetch_contract(monkeypatch):
    monkeypatch.setattr(appmod, "deps", fakes.deps())

    schema = TestClient(appmod.app).get("/openapi.json").json()

    expected_models = {
        "/v1/search": "SearchResponse",
        "/search": "SearchResponse",
        "/v1/fetch": "FetchResponse",
        "/v1/map": "MapResponse",
        "/v1/crawl": "CrawlResponse",
    }
    for path, model_name in expected_models.items():
        assert path in schema["paths"]
        responses = schema["paths"][path]["post"]["responses"]
        assert {"413", "429", "500", "504"}.issubset(responses)
        assert (
            responses["200"]["content"]["application/json"]["schema"]["$ref"]
            == f"#/components/schemas/{model_name}"
        )


def test_health_works_without_environment_variables(monkeypatch):
    for key in ("SEARXNG_URL", "MCP_ALLOWED_HOSTS", "MCP_ALLOWED_ORIGINS"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(appmod, "deps", None)
    monkeypatch.setattr(appmod, "settings", None)

    response = TestClient(appmod.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
