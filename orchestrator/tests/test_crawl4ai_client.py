import anyio
import asyncio
import httpx
import ipaddress
import json
from dataclasses import replace
from pathlib import Path
import pytest

from orchestrator.clients.crawl4ai_client import (
    MAX_FINAL_URL_BYTES,
    MAX_JSON_DEPTH,
    MAX_LINK_BYTES,
    MAX_LINK_ITEMS,
    MAX_METADATA_BYTES,
    MAX_METADATA_ITEMS,
    MAX_RESPONSE_HEADER_BYTES,
    MAX_TITLE_BYTES,
    Crawl4aiExtractor,
)
from orchestrator.observability import reset_request_id, set_request_id
from orchestrator.outcome_codes import FetchOutcomeCode
from orchestrator.tests.crawl4ai_stub import (
    BROWSER,
    NEVER,
    StubbedCrawl4ai,
    crawler,
    page_answer,
    short_file_answer,
    stubbed_extractor,
)
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import FetchIdentity, FetchOptions
from orchestrator.url_safety import UrlSafetyPolicy, is_safe_crawl_url


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "web_intelligence"
MARKDOWN = frozenset({"markdown"})
REQUESTED_PAGE = FetchOptions(identity=FetchIdentity.REQUESTED_PAGE)
SITE_CRAWLER = FetchOptions(identity=FetchIdentity.SITE_CRAWLER)


def _extractor(**kwargs) -> Crawl4aiExtractor:
    policy = UrlSafetyPolicy(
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
    values = {
        "base_url": "http://crawl4ai:11235",
        "concurrency": 1,
        "timeout_s": 25,
        "respect_robots_txt": True,
        "per_host_concurrency": 1,
        "crawler_user_agent": "ThorondorBot/1.0 (+https://example.test/contact)",
        "url_safety": lambda url: is_safe_crawl_url(url, policy),
    }
    values.update(kwargs)
    return Crawl4aiExtractor(**values)


def _fetch_payload(url: str, payload: object, **extractor_kwargs):
    async def exercise():
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=payload))
        )
        try:
            extractor = _extractor(client=client, **extractor_kwargs)
            outcomes = await extractor.fetch(
                [url],
                frozenset({"markdown", "links", "metadata", "raw_html"}),
                True,
                REQUESTED_PAGE,
            )
            return outcomes[0]
        finally:
            await client.aclose()

    return anyio.run(exercise)


def _outcome_from_payload(extractor: Crawl4aiExtractor, url: str, payload: object):
    return anyio.run(
        extractor._outcome_from_payload,
        url,
        payload,
        frozenset({"markdown", "links", "metadata", "raw_html"}),
        0.0,
    )


def _utf8_text(byte_count: int) -> str:
    return "é" * (byte_count // 2) + ("x" if byte_count % 2 else "")


def _nested_json_mapping(depth: int, terminal: object) -> dict[str, object]:
    value = terminal
    for level in reversed(range(depth)):
        value = {f"depth-{level}": value}
    return value


def test_partial_failures_do_not_sink_batch(monkeypatch):
    def handler(req):
        payload = json.loads(req.read().decode())
        if "bad" in payload["urls"][0]:
            return httpx.Response(500, json={})
        return httpx.Response(
            200,
            json={
                "success": True,
                "results": [
                    {
                        "success": True,
                        "url": payload["urls"][0],
                        "metadata": {"title": "Good"},
                        "markdown": {"fit_markdown": "content"},
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(
        _extractor(concurrency=2).extract,
        ["https://good", "https://bad"],
    )

    assert len(out) == 1
    assert out[0].url == "https://good"


def test_site_crawler_sends_the_crawl4ai_docker_api_payload(monkeypatch):
    seen = []

    def handler(req):
        seen.append({"authorization": req.headers.get("authorization")})
        payload = json.loads(req.read().decode())
        seen.append(payload)
        return httpx.Response(
            200,
            json={
                "success": True,
                "results": [
                    {
                        "success": True,
                        "url": payload["urls"][0],
                        "metadata": {"title": "Good"},
                        "markdown": {"raw_markdown": "content"},
                        "cleaned_html": "<article>content</article>",
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    outcomes = anyio.run(
        _extractor(
            api_key="crawl-secret",
            crawler_user_agent="ThorondorBot/9.4 (+https://example.test/contact)",
        ).fetch,
        ["https://good"],
        MARKDOWN,
        False,
        SITE_CRAWLER,
    )

    assert outcomes[0].page.markdown == "content"
    assert outcomes[0].page.html == "<article>content</article>"
    assert seen == [
        {"authorization": "Bearer crawl-secret"},
        {
            "urls": ["https://good"],
            "browser_config": {
                "type": "BrowserConfig",
                "params": {
                    "max_pages_before_recycle": 25,
                    "user_agent": "ThorondorBot/9.4 (+https://example.test/contact)",
                },
            },
            "crawler_config": {
                "type": "CrawlerRunConfig",
                "params": {
                    "stream": False,
                    "cache_mode": "bypass",
                    "check_robots_txt": True,
                    "page_timeout": 15000,
                },
            },
        }
    ]


@pytest.mark.parametrize("respects_robots", (True, False))
def test_requested_page_names_no_user_agent_and_asks_for_no_robots_check(respects_robots):
    url = "https://a.test/page"
    crawl4ai = StubbedCrawl4ai()
    extractor = stubbed_extractor(crawl4ai, respect_robots_txt=respects_robots)

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    assert crawl4ai.urls_by_identity() == {BROWSER: [url]}
    assert crawl4ai.payloads[0]["browser_config"] == {
        "type": "BrowserConfig",
        "params": {"max_pages_before_recycle": 25},
    }
    assert crawl4ai.payloads[0]["crawler_config"] == {
        "type": "CrawlerRunConfig",
        "params": {
            "stream": False,
            "cache_mode": "bypass",
            "check_robots_txt": False,
            "page_timeout": 15000,
        },
    }


@pytest.mark.parametrize("respects_robots", (True, False))
def test_site_crawler_names_itself_and_follows_the_robots_setting(respects_robots):
    url = "https://a.test/page"
    crawl4ai = StubbedCrawl4ai()
    extractor = stubbed_extractor(crawl4ai, respect_robots_txt=respects_robots)

    anyio.run(extractor.fetch, [url], MARKDOWN, False, SITE_CRAWLER)

    assert crawl4ai.urls_by_identity() == {crawler(respects_robots): [url]}


def test_page_reader_has_no_identity_of_its_own_choice():
    extractor = stubbed_extractor(StubbedCrawl4ai())

    with pytest.raises(TypeError, match="identity"):
        FetchOptions()
    with pytest.raises(TypeError, match="options"):
        anyio.run(extractor.fetch, ["https://a.test/page"], MARKDOWN, False)


def test_extract_opens_its_pages_as_requested_pages():
    url = "https://a.test/page"
    crawl4ai = StubbedCrawl4ai()

    pages = anyio.run(stubbed_extractor(crawl4ai).extract, [url])

    assert [page.url for page in pages] == [url]
    assert crawl4ai.urls_by_identity() == {BROWSER: [url]}


@pytest.mark.parametrize("identity", tuple(FetchIdentity))
@pytest.mark.parametrize("settle_s", (2, 0.5))
def test_settle_time_is_sent_in_seconds_as_the_delay_before_the_page_is_read(
    identity, settle_s
):
    url = "https://a.test/page"
    waiting, plain = StubbedCrawl4ai(), StubbedCrawl4ai()

    for crawl4ai, options in (
        (waiting, FetchOptions(identity=identity, settle_s=settle_s)),
        (plain, FetchOptions(identity=identity)),
    ):
        anyio.run(stubbed_extractor(crawl4ai).fetch, [url], MARKDOWN, False, options)

    sent = waiting.payloads[0]["crawler_config"]["params"]
    assert sent.pop("delay_before_return_html") == settle_s
    assert waiting.payloads == plain.payloads


def test_request_id_is_forwarded_to_crawl4ai(monkeypatch):
    seen = {}

    def handler(req):
        seen["request_id"] = req.headers.get("x-request-id")
        payload = json.loads(req.content)
        return httpx.Response(
            200,
            json={
                "success": True,
                "results": [
                    {
                        "success": True,
                        "url": payload["urls"][0],
                        "metadata": {"title": "Good"},
                        "markdown": {"raw_markdown": "content"},
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    token = set_request_id("req-crawl")
    try:
        anyio.run(
            _extractor().extract,
            ["https://good"],
        )
    finally:
        reset_request_id(token)

    assert seen["request_id"] == "req-crawl"


def test_unsafe_redirected_url_is_dropped(monkeypatch):
    seen = []

    async def url_safety(url):
        seen.append(url)
        return False

    def handler(req):
        return httpx.Response(
            200,
            json={
                "success": True,
                "results": [
                    {
                        "success": True,
                        "url": "https://safe.example/start",
                        "redirected_url": "http://127.0.0.1/admin",
                        "markdown": {"raw_markdown": "internal secret"},
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(
        _extractor(url_safety=url_safety).extract,
        ["https://safe.example/start"],
    )

    assert out == []
    assert seen == ["http://127.0.0.1/admin"]


@pytest.mark.parametrize(
    ("item", "expected_final_url"),
    [
        (
            {
                "redirected_url": "https://redirect.example/final",
                "url": "https://item.example/final",
            },
            "https://redirect.example/final",
        ),
        (
            {"redirected_url": None, "url": "https://item.example/final"},
            "https://item.example/final",
        ),
        ({"redirected_url": None, "url": None}, "https://requested.example/start"),
    ],
)
def test_final_url_uses_redirected_url_then_item_url_then_requested_url(item, expected_final_url):
    seen = []
    payload = {
        "success": True,
        "results": [{"success": True, **item, "markdown": {"raw_markdown": "content"}}],
    }

    outcome = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda url: seen.append(url) or True,
    )
    page = outcome.page

    assert outcome.code == FetchOutcomeCode.CONTENT
    assert page is not None
    assert page.url == "https://requested.example/start"
    assert page.requested_url == "https://requested.example/start"
    assert page.final_url == expected_final_url
    assert seen == ([] if expected_final_url == page.url else [expected_final_url])


def test_unsafe_item_url_is_dropped_after_final_url_revalidation():
    seen = []
    payload = {
        "success": True,
        "results": [
            {
                "success": True,
                "url": "https://unsafe.example/final",
                "markdown": {"raw_markdown": "content"},
            }
        ],
    }

    outcome = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda url: seen.append(url) or False,
    )

    assert outcome.code == FetchOutcomeCode.UNSAFE_REDIRECT
    assert outcome.page is None
    assert seen == ["https://unsafe.example/final"]


def test_final_url_accepts_exact_utf8_byte_limit_and_revalidates():
    prefix = "https://final.example/"
    final_url = prefix + _utf8_text(MAX_FINAL_URL_BYTES - len(prefix.encode("utf-8")))
    seen = []
    outcome = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "redirected_url": final_url,
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda url: seen.append(url) or True,
    )
    page = outcome.page

    assert len(final_url.encode("utf-8")) == MAX_FINAL_URL_BYTES
    assert outcome.code == FetchOutcomeCode.CONTENT
    assert page is not None
    assert page.final_url == final_url
    assert seen == [final_url]


def test_oversized_final_url_does_not_return_a_page():
    prefix = "https://final.example/"
    final_url = prefix + _utf8_text(MAX_FINAL_URL_BYTES - len(prefix.encode("utf-8"))) + "x"
    outcome = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "redirected_url": final_url,
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda _url: True,
    )

    assert len(final_url.encode("utf-8")) == MAX_FINAL_URL_BYTES + 1
    assert outcome.code == FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE
    assert outcome.page is None


def test_final_url_that_cannot_be_encoded_as_utf8_does_not_return_a_page():
    outcome = _outcome_from_payload(
        _extractor(url_safety=lambda _url: True),
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "redirected_url": "https://final.example/\ud800",
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
    )

    assert outcome.code == FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE
    assert outcome.page is None


@pytest.mark.parametrize(
    ("header_name", "attribute"),
    [
        ("Content-Type", "content_type"),
        ("ETag", "etag"),
        ("Last-Modified", "last_modified"),
        ("Retry-After", "retry_after"),
    ],
)
def test_allowlisted_response_headers_accept_exact_utf8_byte_limit(header_name, attribute):
    prefix = "text/plain; x=" if header_name == "Content-Type" else ""
    value = prefix + _utf8_text(MAX_RESPONSE_HEADER_BYTES - len(prefix.encode("utf-8")))
    outcome = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "response_headers": {header_name: value},
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda _url: True,
    )
    page = outcome.page

    assert len(value.encode("utf-8")) == MAX_RESPONSE_HEADER_BYTES
    assert page is not None
    assert getattr(page, attribute) == value


@pytest.mark.parametrize(
    ("header_name", "attribute"),
    [
        ("Content-Type", "content_type"),
        ("ETag", "etag"),
        ("Last-Modified", "last_modified"),
        ("Retry-After", "retry_after"),
    ],
)
def test_allowlisted_response_headers_omit_utf8_overflow(header_name, attribute):
    value = _utf8_text(MAX_RESPONSE_HEADER_BYTES) + "x"
    outcome = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "response_headers": {header_name: value},
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda _url: True,
    )
    page = outcome.page

    assert len(value.encode("utf-8")) == MAX_RESPONSE_HEADER_BYTES + 1
    assert page is not None
    assert getattr(page, attribute) is None


@pytest.mark.parametrize(
    ("canonical_header", "fallback_header", "attribute"),
    [
        ("CONTENT-TYPE", "content-type", "content_type"),
        ("ETAG", "etag", "etag"),
        ("LAST-MODIFIED", "last-modified", "last_modified"),
        ("RETRY-AFTER", "retry-after", "retry_after"),
    ],
)
@pytest.mark.parametrize(
    "canonical_value",
    (_utf8_text(MAX_RESPONSE_HEADER_BYTES) + "x", "\ud800"),
    ids=("overflow", "invalid_utf8"),
)
def test_allowlisted_response_headers_do_not_fall_back_from_invalid_canonical_variant(
    canonical_header, fallback_header, attribute, canonical_value
):
    outcome = _outcome_from_payload(
        _extractor(url_safety=lambda _url: True),
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "response_headers": {
                        canonical_header: canonical_value,
                        fallback_header: "fallback",
                    },
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
    )
    page = outcome.page

    assert page is not None
    assert getattr(page, attribute) is None


def test_allowlisted_response_headers_reject_unicode_casefold_lookalike():
    outcome = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "response_headers": {"la\u017ft-modified": "untrusted"},
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda _url: True,
    )
    page = outcome.page

    assert page is not None
    assert page.content_type is None
    assert page.etag is None
    assert page.last_modified is None
    assert page.retry_after is None


def test_allowlisted_response_headers_select_lexicographically_first_case_variant():
    payload = {
        "success": True,
        "results": [
            {
                "success": True,
                "status_code": 203,
                "response_headers": {
                    "content-type": "text/plain; variant=lower",
                    "Content-Type": "text/plain; variant=title",
                    "CONTENT-TYPE": "text/plain; variant=upper",
                    "etag": "lower-etag",
                    "ETag": "title-etag",
                    "ETAG": "upper-etag",
                    "last-modified": "lower-last-modified",
                    "Last-Modified": "title-last-modified",
                    "LAST-MODIFIED": "upper-last-modified",
                    "retry-after": "lower-retry-after",
                    "Retry-After": "title-retry-after",
                    "RETRY-AFTER": "upper-retry-after",
                    "set-cookie": "secret-cookie",
                    "x-internal-token": "secret-token",
                },
                "markdown": {"raw_markdown": "content"},
            }
        ],
    }

    page = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.status_code == 203
    assert page.content_type == "text/plain; variant=upper"
    assert page.etag == "upper-etag"
    assert page.last_modified == "upper-last-modified"
    assert page.retry_after == "upper-retry-after"
    assert not hasattr(page, "response_headers")
    assert "secret-cookie" not in page.__dict__.values()
    assert "secret-token" not in page.__dict__.values()


def test_malformed_fetch_provenance_is_ignored_without_affecting_page_content():
    payload = {
        "success": True,
        "results": [
            {
                "success": True,
                "redirected_url": 7,
                "url": [],
                "status_code": True,
                "response_headers": ["not", "headers"],
                "metadata": ["not", "metadata"],
                "links": "not links",
                "title": ["not", "a title"],
                "markdown": {"raw_markdown": "content"},
            }
        ],
    }

    page = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.title == "https://requested.example/start"
    assert page.markdown == "content"
    assert page.requested_url == "https://requested.example/start"
    assert page.final_url == "https://requested.example/start"
    assert page.status_code is None
    assert page.content_type is None
    assert page.etag is None
    assert page.last_modified is None
    assert page.metadata == {}
    assert page.links == {}


@pytest.mark.parametrize("title_source", ("item", "metadata", "source"))
def test_page_title_preserves_utf8_boundary_and_precedence(title_source):
    boundary_title = _utf8_text(MAX_TITLE_BYTES)
    source_url = "https://requested.example/start"
    item = {"success": True, "markdown": {"raw_markdown": "content"}}

    if title_source == "item":
        item["title"] = boundary_title
        item["metadata"] = {"title": "metadata fallback"}
        expected_title = boundary_title
    elif title_source == "metadata":
        item["metadata"] = {"title": boundary_title}
        expected_title = boundary_title
    else:
        source_prefix = "https://requested.example/"
        source_url = source_prefix + _utf8_text(MAX_TITLE_BYTES - len(source_prefix.encode("utf-8")))
        expected_title = source_url

    page = _fetch_payload(
        source_url,
        {"success": True, "results": [item]},
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.title == expected_title
    assert len(page.title.encode("utf-8")) == MAX_TITLE_BYTES


@pytest.mark.parametrize("title_source", ("item", "metadata", "source"))
def test_page_title_truncates_utf8_overflow_without_changing_precedence(title_source):
    boundary_title = _utf8_text(MAX_TITLE_BYTES)
    source_url = "https://requested.example/start"
    item = {"success": True, "markdown": {"raw_markdown": "content"}}

    if title_source == "item":
        item["title"] = boundary_title + "🙂"
        item["metadata"] = {"title": "metadata fallback"}
        expected_title = boundary_title
    elif title_source == "metadata":
        item["metadata"] = {"title": boundary_title + "🙂"}
        expected_title = boundary_title
    else:
        source_prefix = "https://requested.example/"
        source_url = source_prefix + _utf8_text(MAX_TITLE_BYTES - len(source_prefix.encode("utf-8"))) + "🙂"
        expected_title = source_url[:-1]

    page = _fetch_payload(
        source_url,
        {"success": True, "results": [item]},
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.url == source_url
    assert page.title == expected_title
    assert len(page.title.encode("utf-8")) == MAX_TITLE_BYTES


def test_oversized_metadata_title_is_not_retained_or_unbounded():
    oversized_title = _utf8_text(MAX_METADATA_BYTES + 2)
    page = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    "metadata": {"title": oversized_title},
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.metadata == {}
    assert page.title == _utf8_text(MAX_TITLE_BYTES)
    assert len(page.title.encode("utf-8")) == MAX_TITLE_BYTES


def test_metadata_and_links_nested_item_limits_are_exact():
    payload = {
        "success": True,
        "results": [
            {
                "success": True,
                "metadata": {
                    "group": {f"item-{index:02d}": index for index in reversed(range(MAX_METADATA_ITEMS))}
                },
                "links": {"group": list(range(MAX_LINK_ITEMS))},
                "markdown": {"raw_markdown": "content"},
            }
        ],
    }

    page = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.metadata == {
        "group": {f"item-{index:02d}": index for index in range(MAX_METADATA_ITEMS - 1)}
    }
    assert page.links == {"group": list(range(MAX_LINK_ITEMS - 1))}


@pytest.mark.parametrize("field", ("metadata", "links"))
def test_metadata_and_links_filter_nested_json_in_deterministic_mapping_order(field):
    upstream_value = {
        "z": "outer-last",
        "nested": {
            "z": "nested-last",
            "list": [
                "first",
                float("nan"),
                {"z": "inner-last", "drop": object(), "a": "inner-first"},
                ["retained", object()],
                float("inf"),
            ],
            "nan": float("nan"),
            "negative_infinity": float("-inf"),
            "finite": 1.5,
            "object": object(),
            7: "ignored-key",
        },
        "a": "outer-first",
        1: "ignored-key",
    }
    expected = {
        "a": "outer-first",
        "nested": {
            "finite": 1.5,
            "list": ["first", {"a": "inner-first", "z": "inner-last"}, ["retained"]],
            "z": "nested-last",
        },
        "z": "outer-last",
    }

    page = _outcome_from_payload(
        _extractor(url_safety=lambda _url: True),
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    field: upstream_value,
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
    ).page

    assert page is not None
    retained = getattr(page, field)
    assert retained == expected
    assert list(retained) == ["a", "nested", "z"]
    assert list(retained["nested"]) == ["finite", "list", "z"]
    assert list(retained["nested"]["list"][1]) == ["a", "z"]
    assert json.loads(json.dumps(retained, allow_nan=False)) == expected


@pytest.mark.parametrize("field", ("metadata", "links"))
def test_metadata_and_links_retain_max_json_depth_and_drop_deeper_branch(field):
    at_limit = _nested_json_mapping(MAX_JSON_DEPTH, "retained")
    beyond_limit = _nested_json_mapping(MAX_JSON_DEPTH + 1, "dropped")
    page = _fetch_payload(
        "https://requested.example/start",
        {
            "success": True,
            "results": [
                {
                    "success": True,
                    field: {"within": at_limit, "outside": beyond_limit},
                    "markdown": {"raw_markdown": "content"},
                }
            ],
        },
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    retained = getattr(page, field)
    assert retained == {
        "outside": _nested_json_mapping(MAX_JSON_DEPTH - 1, {}),
        "within": at_limit,
    }
    assert json.loads(json.dumps(retained, allow_nan=False, sort_keys=True)) == retained
    at_limit_value = retained["within"]
    beyond_limit_value = retained["outside"]
    for level in range(MAX_JSON_DEPTH):
        at_limit_value = at_limit_value[f"depth-{level}"]
    for level in range(MAX_JSON_DEPTH - 1):
        beyond_limit_value = beyond_limit_value[f"depth-{level}"]
    assert at_limit_value == "retained"
    assert beyond_limit_value == {}
    assert f"depth-{MAX_JSON_DEPTH - 1}" not in beyond_limit_value


@pytest.mark.parametrize(
    ("field", "max_bytes"),
    [("metadata", MAX_METADATA_BYTES), ("links", MAX_LINK_BYTES)],
)
def test_metadata_and_links_byte_limits_use_utf8_without_logging_discarded_content(field, max_bytes, caplog):
    value = "é" * ((max_bytes - len(b'{"a":""}')) // 2)
    discarded_value = f"{field}-discarded-secret"
    field_value = {"z_discarded": discarded_value, "a": value}
    payload = {
        "success": True,
        "results": [{"success": True, field: field_value, "markdown": {"raw_markdown": "content"}}],
    }

    page = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    retained = getattr(page, field)
    assert retained == {"a": value}
    assert len(value) < max_bytes
    assert len(json.dumps(retained, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) == max_bytes
    assert discarded_value not in caplog.text


def test_old_payload_keeps_existing_page_behavior_with_additive_provenance_defaults():
    payload = {
        "success": True,
        "results": [
            {
                "success": True,
                "url": "https://requested.example/start",
                "metadata": {"title": "Good"},
                "markdown": {"raw_markdown": "content"},
                "cleaned_html": "<article>content</article>",
            }
        ],
    }

    page = _fetch_payload(
        "https://requested.example/start",
        payload,
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.url == "https://requested.example/start"
    assert page.title == "Good"
    assert page.markdown == "content"
    assert page.html == "<article>content</article>"
    assert page.requested_url == "https://requested.example/start"
    assert page.final_url == "https://requested.example/start"
    assert page.status_code is None
    assert page.content_type is None
    assert page.etag is None
    assert page.last_modified is None
    assert page.metadata == {"title": "Good"}
    assert page.links == {}


def test_posts_original_url_without_target_site_preflight(monkeypatch):
    seen = []

    def handler(req):
        seen.append(req.method)
        assert req.method == "POST"
        payload = json.loads(req.content)
        assert payload["urls"] == ["https://safe.example/start"]
        return httpx.Response(
            200,
            json={
                "success": True,
                "results": [
                    {
                        "success": True,
                        "url": "https://safe.example/start",
                        "markdown": {"raw_markdown": "content"},
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(
        _extractor().extract,
        ["https://safe.example/start"],
    )

    assert [page.url for page in out] == ["https://safe.example/start"]
    assert seen == ["POST"]


def test_finished_pages_are_kept_when_another_page_never_ends():
    urls = [
        "https://a.test/fast",
        "https://b.test/fast",
        "https://c.test/fast",
        "https://d.test/endless",
    ]
    crawl4ai = StubbedCrawl4ai(seconds={urls[3]: NEVER})

    outcomes, ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, timeout_s=25).fetch, urls, MARKDOWN, False, REQUESTED_PAGE
    )

    assert [outcome.requested_url for outcome in outcomes] == urls
    assert [outcome.code for outcome in outcomes] == [
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.UPSTREAM_TIMEOUT,
    ]
    assert ended_at == 25


def test_page_whose_answer_stops_halfway_is_an_upstream_timeout():
    class StalledBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"results": ['
            await asyncio.Event().wait()

    async def handler(_request):
        return httpx.Response(200, stream=StalledBody())

    outcomes, ended_at = run_in_virtual_time(
        stubbed_extractor(handler, timeout_s=25).fetch,
        ["https://a.test/stalled"],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == FetchOutcomeCode.UPSTREAM_TIMEOUT
    assert ended_at == 25


def test_twelve_pages_are_all_read_through_four_slots():
    urls = [f"https://site-{index}.test/page" for index in range(12)]
    crawl4ai = StubbedCrawl4ai(seconds=dict.fromkeys(urls, 3))

    outcomes, ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, concurrency=4).fetch, urls, MARKDOWN, False, REQUESTED_PAGE
    )

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 12
    assert crawl4ai.most_open_requests == 4
    assert ended_at == 9


def test_two_pages_of_one_host_are_read_one_after_the_other_through_one_host_slot():
    first, second = "https://a.test/1", "https://a.test/2"
    crawl4ai = StubbedCrawl4ai(seconds={first: 5, second: 5})

    outcomes, _ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, concurrency=4, per_host_concurrency=1).fetch,
        [first, second],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 2
    assert sorted(crawl4ai.sent_at.values()) == [0, 5]


def test_page_that_waits_for_its_host_leaves_the_process_slot_to_another_host():
    crawl4ai = StubbedCrawl4ai(
        seconds={"https://a.test/1": 10, "https://a.test/2": 10}
    )

    outcomes, _ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, concurrency=2, per_host_concurrency=1).fetch,
        ["https://a.test/1", "https://a.test/2", "https://b.test/1"],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 3
    assert crawl4ai.sent_at["https://b.test/1"] == 0


@pytest.mark.parametrize(
    ("concurrency", "per_host_concurrency", "waiting"),
    [(1, 2, "https://b.test/waiting"), (2, 1, "https://a.test/waiting")],
    ids=("process", "per_host"),
)
def test_page_that_never_got_a_slot_is_capacity_unavailable(
    concurrency, per_host_concurrency, waiting
):
    endless = "https://a.test/endless"
    crawl4ai = StubbedCrawl4ai(seconds={endless: NEVER})

    outcomes, _ended_at = run_in_virtual_time(
        stubbed_extractor(
            crawl4ai,
            concurrency=concurrency,
            per_host_concurrency=per_host_concurrency,
        ).fetch,
        [endless, waiting],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert [outcome.code for outcome in outcomes] == [
        FetchOutcomeCode.UPSTREAM_TIMEOUT,
        FetchOutcomeCode.CAPACITY_UNAVAILABLE,
    ]
    assert list(crawl4ai.sent_at) == [endless]


@pytest.mark.parametrize(
    ("timeout_s", "page_timeout_s", "expected_ms"),
    [(25, 15, 15000), (25, 2.5, 2500), (16, 15, 15000), (10, 15, 9000), (2, 15, 1000)],
)
def test_page_timeout_is_the_smaller_of_its_limit_and_the_batch_time_less_a_second(
    timeout_s, page_timeout_s, expected_ms
):
    url = "https://a.test/page"
    crawl4ai = StubbedCrawl4ai()

    run_in_virtual_time(
        stubbed_extractor(
            crawl4ai, timeout_s=timeout_s, page_timeout_s=page_timeout_s
        ).fetch,
        [url],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert crawl4ai.page_timeouts == {url: expected_ms}
    assert type(crawl4ai.page_timeouts[url]) is int


@pytest.mark.parametrize(
    ("waited_s", "expected_ms"), [(5, 15000), (14.5, 9500), (23, 1000)]
)
@pytest.mark.parametrize(
    ("concurrency", "per_host_concurrency", "second"),
    [(1, 2, "https://b.test/second"), (2, 1, "https://a.test/second")],
    ids=("process", "per_host"),
)
def test_page_that_waited_for_a_slot_gets_a_page_timeout_from_the_time_left(
    concurrency, per_host_concurrency, second, waited_s, expected_ms
):
    first = "https://a.test/first"
    crawl4ai = StubbedCrawl4ai(seconds={first: waited_s})

    outcomes, _ended_at = run_in_virtual_time(
        stubbed_extractor(
            crawl4ai,
            concurrency=concurrency,
            per_host_concurrency=per_host_concurrency,
            timeout_s=25,
        ).fetch,
        [first, second],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 2
    assert crawl4ai.sent_at[second] == waited_s
    assert crawl4ai.page_timeouts[second] == expected_ms


def test_page_is_not_sent_with_less_than_two_seconds_left():
    first, second = "https://a.test/first", "https://b.test/second"
    crawl4ai = StubbedCrawl4ai(seconds={first: 23.5})

    outcomes, _ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, concurrency=1, timeout_s=25).fetch,
        [first, second],
        MARKDOWN,
        False,
        REQUESTED_PAGE,
    )

    assert [outcome.code for outcome in outcomes] == [
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.CAPACITY_UNAVAILABLE,
    ]
    assert list(crawl4ai.sent_at) == [first]


@pytest.mark.parametrize(
    ("waited_s", "settle_s", "expected_ms"),
    [
        (0, 2, 15000),
        (7, 2, 15000),
        (9, None, 15000),
        (9, 0.5, 14500),
        (9, 2, 13000),
        (21, 2, 1000),
        (22.5, 0.5, 1000),
    ],
)
def test_settle_time_comes_out_of_the_page_timeout_near_the_batch_deadline(
    waited_s, settle_s, expected_ms
):
    first, second = "https://a.test/first", "https://b.test/second"
    crawl4ai = StubbedCrawl4ai(seconds={first: waited_s})
    extractor = stubbed_extractor(crawl4ai, concurrency=1, timeout_s=25, page_timeout_s=15)

    async def fetch_after_another_page():
        occupied = asyncio.create_task(extractor.fetch([first], MARKDOWN, False, REQUESTED_PAGE))
        waiting = asyncio.create_task(
            extractor.fetch(
                [second], MARKDOWN, False, replace(REQUESTED_PAGE, settle_s=settle_s)
            )
        )
        await occupied
        return await waiting

    outcomes, _ended_at = run_in_virtual_time(fetch_after_another_page)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    assert crawl4ai.sent_at[second] == waited_s
    assert crawl4ai.page_timeouts[second] == expected_ms


@pytest.mark.parametrize(("waited_s", "settle_s"), [(21.5, 2), (22.75, 0.5), (23.5, None)])
def test_page_is_not_sent_with_less_than_two_seconds_and_its_settle_time_left(
    waited_s, settle_s
):
    first, second = "https://a.test/first", "https://b.test/second"
    crawl4ai = StubbedCrawl4ai(seconds={first: waited_s})

    outcomes, ended_at = run_in_virtual_time(
        stubbed_extractor(crawl4ai, concurrency=1, timeout_s=25).fetch,
        [first, second],
        MARKDOWN,
        False,
        replace(REQUESTED_PAGE, settle_s=settle_s),
    )

    assert [outcome.code for outcome in outcomes] == [
        FetchOutcomeCode.CONTENT,
        FetchOutcomeCode.CAPACITY_UNAVAILABLE,
    ]
    assert list(crawl4ai.sent_at) == [first]
    assert ended_at == waited_s


@pytest.mark.parametrize(
    ("concurrency", "per_host_concurrency", "second"),
    [(1, 2, "https://b.test/2"), (2, 1, "https://a.test/2")],
    ids=("process", "per_host"),
)
def test_fetch_waits_for_the_slot_that_another_fetch_holds(
    concurrency, per_host_concurrency, second
):
    first = "https://a.test/1"
    crawl4ai = StubbedCrawl4ai(seconds={first: 10})
    extractor = stubbed_extractor(
        crawl4ai,
        concurrency=concurrency,
        per_host_concurrency=per_host_concurrency,
    )

    async def fetch_both():
        return await asyncio.gather(
            extractor.fetch([first], MARKDOWN, False, REQUESTED_PAGE),
            extractor.fetch([second], MARKDOWN, False, REQUESTED_PAGE),
        )

    batches, _ended_at = run_in_virtual_time(fetch_both)

    assert [batch[0].code for batch in batches] == [FetchOutcomeCode.CONTENT] * 2
    assert crawl4ai.sent_at == {first: 0, second: 10}


def test_every_slot_is_free_again_after_a_batch_deadline():
    endless = "https://a.test/endless"
    crawl4ai = StubbedCrawl4ai(seconds={endless: NEVER})
    extractor = stubbed_extractor(crawl4ai, concurrency=1, per_host_concurrency=1)

    async def fetch_after_a_deadline():
        await extractor.fetch(
            [endless, "https://a.test/waiting", "https://b.test/waiting"],
            MARKDOWN,
            False,
            REQUESTED_PAGE,
        )
        return await extractor.fetch(
            ["https://a.test/later", "https://b.test/later"], MARKDOWN, False, REQUESTED_PAGE
        )

    outcomes, ended_at = run_in_virtual_time(fetch_after_a_deadline)

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 2
    assert ended_at == 25


def test_concurrency_is_bounded(monkeypatch):
    active = 0
    peak = 0

    async def exercise():
        two_active = anyio.Event()

        async def handler(req):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            if active == 2:
                two_active.set()
            with anyio.fail_after(1):
                await two_active.wait()
            active -= 1
            return httpx.Response(200, json={"title": "T", "markdown": "content"})

        transport = httpx.MockTransport(handler)
        real_async_client = httpx.AsyncClient
        monkeypatch.setattr(
            httpx,
            "AsyncClient",
            lambda *a, **k: real_async_client(transport=transport),
        )

        await _extractor(concurrency=2).extract(
            ["https://a.test", "https://b.test", "https://c.test"]
        )

    anyio.run(exercise)

    assert peak == 2


def test_per_host_concurrency_is_bounded(monkeypatch):
    active_by_host = {}
    peak_by_host = {}

    async def handler(req):
        payload = json.loads(req.content)
        host = payload["urls"][0].split("/")[2]
        active_by_host[host] = active_by_host.get(host, 0) + 1
        peak_by_host[host] = max(peak_by_host.get(host, 0), active_by_host[host])
        await anyio.sleep(0.01)
        active_by_host[host] -= 1
        return httpx.Response(
            200,
            json={
                "success": True,
                "results": [
                    {
                        "success": True,
                        "url": payload["urls"][0],
                        "metadata": {"title": host},
                        "markdown": {"raw_markdown": "content"},
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    anyio.run(
        _extractor(concurrency=3).extract,
        ["https://a.test/1", "https://a.test/2", "https://b.test/1"],
    )

    assert peak_by_host["a.test"] == 1


def test_fetch_returns_typed_content_outcome(monkeypatch):
    def handler(req):
        url = json.loads(req.content)["urls"][0]
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "success": True,
                        "url": url,
                        "redirected_url": "https://a.test/final",
                        "status_code": 203,
                        "response_headers": {
                            "Content-Type": "text/html",
                            "ETag": '"v1"',
                            "Set-Cookie": "secret",
                        },
                        "metadata": {"title": "Final", "language": "en"},
                        "links": {"internal": [{"href": "/next"}]},
                        "markdown": {"raw_markdown": "# Final\n\nBody."},
                        "cleaned_html": "<article>Body.</article>",
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    extractor = _extractor(client=client, url_safety=lambda _url: True)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test/start"],
        frozenset({"markdown", "links", "metadata", "raw_html"}),
        True,
        REQUESTED_PAGE,
    )

    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.code == FetchOutcomeCode.CONTENT
    assert outcome.requested_url == "https://a.test/start"
    assert outcome.final_url == "https://a.test/final"
    assert outcome.status_code == 203
    assert outcome.content_type == "text/html"
    assert outcome.etag == '"v1"'
    assert outcome.last_modified is None
    assert outcome.links == {"internal": [{"href": "/next"}]}
    assert outcome.metadata == {"language": "en", "title": "Final"}
    assert outcome.page is not None
    assert outcome.page.markdown == "# Final\n\nBody."
    assert outcome.page.html == "<article>Body.</article>"

    anyio.run(client.aclose)


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(200, text="not json"), FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE),
        (httpx.Response(429, json={}), FetchOutcomeCode.RATE_LIMITED),
        (httpx.Response(503, json={}), FetchOutcomeCode.UPSTREAM_FAILURE),
    ],
)
def test_fetch_maps_upstream_failures_to_closed_outcomes(monkeypatch, response, expected):
    transport = httpx.MockTransport(lambda _req: response)
    client = httpx.AsyncClient(transport=transport)
    extractor = _extractor(client=client)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test"],
        frozenset({"markdown"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == expected
    anyio.run(client.aclose)


def test_fetch_maps_transport_timeout_to_closed_outcome():
    def handler(req):
        raise httpx.ReadTimeout("slow", request=req)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    extractor = _extractor(client=client)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test"],
        frozenset({"markdown"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == FetchOutcomeCode.UPSTREAM_TIMEOUT
    anyio.run(client.aclose)


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        (
            {
                "success": False,
                "status_code": 403,
                "error_message": "Access denied by robots.txt",
            },
            FetchOutcomeCode.ROBOTS_REFUSED,
        ),
        (
            {
                "success": True,
                "status_code": 403,
                "markdown": "Verify you are human with this CAPTCHA",
            },
            FetchOutcomeCode.CHALLENGE,
        ),
        (
            {
                "success": True,
                "status_code": 200,
                "markdown": "",
                "html": "<html><script>window.app = true</script></html>",
            },
            FetchOutcomeCode.EMPTY_SHELL,
        ),
        (
            {
                "success": True,
                "status_code": 200,
                "markdown": "",
                "html": "",
            },
            FetchOutcomeCode.EXTRACTION_EMPTY,
        ),
    ],
)
def test_fetch_classifies_non_content_outcomes(item, expected):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"results": [item]})
        )
    )
    extractor = _extractor(client=client)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test"],
        frozenset({"markdown", "javascript"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == expected
    anyio.run(client.aclose)


@pytest.mark.parametrize(
    ("fixture_name", "expected"),
    [
        ("challenge-shell.html", FetchOutcomeCode.CHALLENGE),
        ("javascript-shell.html", FetchOutcomeCode.EMPTY_SHELL),
    ],
)
def test_fetch_classifies_checked_in_shell_fixtures(fixture_name, expected):
    html = (FIXTURE_ROOT / fixture_name).read_text(encoding="utf-8")
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "success": True,
                            "status_code": 200,
                            "html": html,
                            "markdown": "",
                        }
                    ]
                },
            )
        )
    )
    extractor = _extractor(client=client)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://fixtures.thorondor.test/page"],
        frozenset({"markdown", "javascript"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == expected
    anyio.run(client.aclose)


@pytest.mark.parametrize(
    ("content_type", "capabilities", "expected"),
    [
        (
            "application/pdf",
            frozenset({"markdown"}),
            FetchOutcomeCode.UNSUPPORTED_CAPABILITY,
        ),
        (
            "application/pdf",
            frozenset({"markdown", "pdf"}),
            FetchOutcomeCode.CONTENT,
        ),
        (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            frozenset({"markdown", "document"}),
            FetchOutcomeCode.CONTENT,
        ),
        (
            "application/xml",
            frozenset({"markdown", "raw_html"}),
            FetchOutcomeCode.CONTENT,
        ),
        (
            "image/png",
            frozenset({"markdown"}),
            FetchOutcomeCode.UNSUPPORTED_CONTENT,
        ),
    ],
)
def test_fetch_enforces_document_capabilities(content_type, capabilities, expected):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "success": True,
                            "response_headers": {"Content-Type": content_type},
                            "markdown": "extracted document text",
                        }
                    ]
                },
            )
        )
    )
    extractor = _extractor(client=client)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test/document"],
        capabilities,
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == expected
    anyio.run(client.aclose)


def test_xml_page_prefers_well_formed_raw_html_over_cleaned_html():
    raw_html = (
        '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>https://example.com/page</loc></url>"
        "</urlset></body></html>"
    )
    page = _fetch_payload(
        "https://example.com/sitemap.xml",
        {
            "results": [
                {
                    "success": True,
                    "response_headers": {"Content-Type": "application/xml"},
                    "markdown": {"raw_markdown": "https://example.com/page"},
                    "cleaned_html": "<html><body><urlset></body></html>",
                    "html": raw_html,
                }
            ]
        },
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.html == raw_html
    assert page.raw_html == raw_html


def test_html_page_keeps_the_html_that_the_browser_rendered():
    page = _fetch_payload(
        "https://example.com/product",
        {
            "results": [
                {
                    "success": True,
                    "markdown": "Out of stock",
                    "cleaned_html": "<main>Out of stock</main>",
                    "html": '<button id="stock">Out of stock</button>',
                }
            ]
        },
        url_safety=lambda _url: True,
    ).page

    assert page is not None
    assert page.html == '<button id="stock">Out of stock</button>'
    assert page.raw_html == '<button id="stock">Out of stock</button>'


def _text_with_marker(characters: int) -> str:
    return ("captcha" + " word" * characters)[:characters - 1] + "."


@pytest.mark.parametrize(
    ("status", "visible_characters", "expected"),
    [
        (200, 499, FetchOutcomeCode.CHALLENGE),
        (200, 500, FetchOutcomeCode.CONTENT),
        (404, 499, FetchOutcomeCode.CHALLENGE),
        (404, 3000, FetchOutcomeCode.CONTENT),
        (500, 3000, FetchOutcomeCode.CONTENT),
        (None, 3000, FetchOutcomeCode.CONTENT),
        (403, 3000, FetchOutcomeCode.CHALLENGE),
        (503, 3000, FetchOutcomeCode.CHALLENGE),
    ],
)
def test_challenge_marker_counts_only_on_a_refusal_or_a_short_page(
    status, visible_characters, expected
):
    url = "https://a.test/page"
    text = _text_with_marker(visible_characters)
    extractor = stubbed_extractor(
        StubbedCrawl4ai({url: page_answer(url, text, status=status)})
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert len(text) == visible_characters
    assert outcomes[0].code == expected


@pytest.mark.parametrize(
    ("content_type", "status", "expected"),
    [
        ("text/plain", 200, FetchOutcomeCode.CONTENT),
        ("application/json; charset=utf-8", 200, FetchOutcomeCode.CONTENT),
        ("application/json", 403, FetchOutcomeCode.CHALLENGE),
        ("text/html", 200, FetchOutcomeCode.CHALLENGE),
        ("application/xhtml+xml", 200, FetchOutcomeCode.CHALLENGE),
    ],
)
def test_text_file_that_names_a_challenge_marker_is_content(content_type, status, expected):
    url = "https://a.test/robots.txt"
    text = "User-agent: * Disallow: /captcha/ Disallow: /private/ Disallow: /search/"
    extractor = stubbed_extractor(
        StubbedCrawl4ai(
            {url: page_answer(url, text, status=status, content_type=content_type)}
        )
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == expected


def test_text_of_scripts_and_styles_does_not_make_a_challenge_page_long():
    url = "https://a.test/check"
    text = "Complete the CAPTCHA to continue."
    html = (
        f"<html><head><style>{'.box{color:red}' * 500}</style>"
        f"<script>{'var state = 1;' * 500}</script></head>"
        f"<body><p>{text}</p></body></html>"
    )
    extractor = stubbed_extractor(
        StubbedCrawl4ai({url: page_answer(url, text, html=html)})
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.CHALLENGE


def test_article_whose_form_loads_a_captcha_script_is_content():
    url = "https://a.test/article"
    text = "The committee published its yearly report about river traffic. " * 40
    html = (
        '<html><head><script src="https://captcha.test/captcha.js"></script></head>'
        f'<body><article><p>{text}</p></article><div class="captcha"></div></body></html>'
    )
    extractor = stubbed_extractor(
        StubbedCrawl4ai({url: page_answer(url, text, html=html)})
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT


@pytest.mark.parametrize("status", (403, 404, 500, 503))
def test_error_page_with_text_is_content_with_its_status(status):
    url = "https://a.test/page"
    extractor = stubbed_extractor(
        StubbedCrawl4ai(
            {url: page_answer(url, "The archive moved to a new address.", status=status)}
        )
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    assert outcomes[0].status_code == status


@pytest.mark.parametrize(
    ("status", "error_message", "expected"),
    [
        (
            403,
            "Blocked by anti-bot protection: Cloudflare JS challenge",
            FetchOutcomeCode.CHALLENGE,
        ),
        (
            403,
            "Blocked by anti-bot protection: HTTP 403 with HTML content (2140 bytes)",
            FetchOutcomeCode.CHALLENGE,
        ),
        (
            502,
            "Blocked by anti-bot protection: Structural: no <body> tag (120 bytes)",
            FetchOutcomeCode.UPSTREAM_FAILURE,
        ),
        (
            503,
            "Blocked by anti-bot protection: HTTP 503 with HTML content (2140 bytes)",
            FetchOutcomeCode.UPSTREAM_FAILURE,
        ),
        (None, "Page.goto: Timeout 15000ms exceeded.", FetchOutcomeCode.UPSTREAM_TIMEOUT),
        (None, "Timeout while the browser started", FetchOutcomeCode.UPSTREAM_FAILURE),
        (None, "", FetchOutcomeCode.UPSTREAM_FAILURE),
        (None, None, FetchOutcomeCode.UPSTREAM_FAILURE),
    ],
)
def test_reason_of_a_failed_page_decides_its_outcome(status, error_message, expected):
    url = "https://a.test/page"
    extractor = stubbed_extractor(
        StubbedCrawl4ai(
            {
                url: page_answer(
                    url,
                    "Service notice.",
                    status=status,
                    error_message=error_message,
                    success=False,
                )
            }
        )
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == expected
    assert outcomes[0].status_code == status
    assert outcomes[0].page is None


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (
            {
                "status": 429,
                "redirected_url": "https://unsafe.test/",
                "error_message": "Blocked by anti-bot protection: HTTP 429 Too Many Requests",
            },
            FetchOutcomeCode.UNSAFE_REDIRECT,
        ),
        (
            {"status": 429, "error_message": "Access denied by robots.txt"},
            FetchOutcomeCode.RATE_LIMITED,
        ),
        (
            {"status": 403, "error_message": "Access denied by robots.txt"},
            FetchOutcomeCode.ROBOTS_REFUSED,
        ),
        (
            {
                "status": 503,
                "error_message": "Blocked by anti-bot protection: HTTP 503 with HTML content (90 bytes)",
            },
            FetchOutcomeCode.CHALLENGE,
        ),
        (
            {
                "status": 200,
                "error_message": "Page.goto: Timeout 15000ms exceeded.",
            },
            FetchOutcomeCode.CHALLENGE,
        ),
    ],
    ids=(
        "unsafe-redirect-before-rate-limit",
        "rate-limit-before-robots",
        "robots-before-challenge",
        "marker-after-excluded-reason",
        "marker-before-timeout",
    ),
)
def test_first_matching_condition_decides_the_outcome(answer, expected):
    url = "https://a.test/page"
    extractor = stubbed_extractor(
        StubbedCrawl4ai(
            {url: page_answer(url, "Complete the CAPTCHA.", success=False, **answer)}
        ),
        url_safety=lambda final_url: "unsafe" not in final_url,
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == expected


@pytest.mark.parametrize(
    ("content_type", "status", "reason"),
    [
        ("text/plain", 200, None),
        ("text/plain; charset=utf-8", 203, "Near-empty content (24 bytes) with HTTP 203"),
        ("application/json", 200, None),
        ("application/xml", 299, None),
    ],
)
def test_text_file_marked_as_failed_for_its_little_text_is_content(
    content_type, status, reason
):
    url = "https://a.test/file"
    text = '{"ready": true}'
    extractor = stubbed_extractor(
        StubbedCrawl4ai(
            {
                url: short_file_answer(
                    url, text, content_type=content_type, status=status, reason=reason
                )
            }
        )
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    assert outcomes[0].status_code == status
    assert text in outcomes[0].page.markdown


@pytest.mark.parametrize(
    ("content_type", "status", "reason", "expected"),
    [
        ("text/html", 200, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        (
            "text/html; charset=utf-8",
            200,
            "Near-empty content (24 bytes) with HTTP 200",
            FetchOutcomeCode.UPSTREAM_FAILURE,
        ),
        ("application/xhtml+xml", 200, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        ("application/octet-stream", 200, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        ("", 200, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        ("text/plain", 404, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        ("text/plain", 300, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        ("text/plain", None, None, FetchOutcomeCode.UPSTREAM_FAILURE),
        ("text/plain", 200, "Cloudflare JS challenge", FetchOutcomeCode.CHALLENGE),
    ],
)
def test_other_failed_page_with_little_text_stays_a_failure(
    content_type, status, reason, expected
):
    url = "https://a.test/page"
    extractor = stubbed_extractor(
        StubbedCrawl4ai(
            {
                url: short_file_answer(
                    url, "Ready.", content_type=content_type, status=status, reason=reason
                )
            }
        )
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == expected
    assert outcomes[0].page is None


def test_failed_page_is_a_timeout_before_its_content_type_counts():
    url = "https://a.test/chart.png"
    answer = page_answer(
        url,
        "",
        html="",
        status=None,
        success=False,
        content_type="image/png",
        error_message="Page.goto: Timeout 15000ms exceeded.",
    )
    extractor = stubbed_extractor(StubbedCrawl4ai({url: answer}))

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.UPSTREAM_TIMEOUT


def test_unsafe_redirect_takes_precedence_over_page_classification():
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "success": True,
                            "redirected_url": "http://127.0.0.1/admin",
                            "markdown": "Verify you are human with this CAPTCHA",
                        }
                    ]
                },
            )
        )
    )
    extractor = _extractor(client=client, url_safety=lambda _url: False)

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test/start"],
        frozenset({"markdown"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == FetchOutcomeCode.UNSAFE_REDIRECT
    anyio.run(client.aclose)


def test_fetch_leaves_the_size_of_a_page_to_its_caller():
    url = "https://a.test/long"
    text = "x" * 300_000
    extractor = stubbed_extractor(StubbedCrawl4ai({url: page_answer(url, text)}))

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    assert outcomes[0].page is not None
    assert outcomes[0].page.markdown == text


@pytest.mark.parametrize(
    ("bytes_over_the_limit", "expected"),
    [(0, FetchOutcomeCode.CONTENT), (1, FetchOutcomeCode.CONTENT_TOO_LARGE)],
)
def test_answer_of_one_page_is_limited_by_its_own_byte_limit(
    bytes_over_the_limit, expected
):
    url = "https://a.test/page"
    body = json.dumps(page_answer(url, "é" * 500)).encode("utf-8")
    extractor = _extractor(
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda _req: httpx.Response(200, content=body)
            )
        ),
        max_crawl_response_bytes=len(body) - bytes_over_the_limit,
    )

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, REQUESTED_PAGE)

    assert outcomes[0].code == expected


def test_fetch_stops_reading_an_answer_at_its_byte_limit():
    class ChunkedBody(httpx.AsyncByteStream):
        def __init__(self):
            self.yielded = 0

        async def __aiter__(self):
            for chunk in (b"x" * 40, b"y" * 40, b"z" * 40):
                self.yielded += 1
                yield chunk

    stream = ChunkedBody()
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, stream=stream)
        )
    )
    extractor = _extractor(
        client=client,
        max_crawl_response_bytes=64,
    )

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test"],
        frozenset({"markdown"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == FetchOutcomeCode.CONTENT_TOO_LARGE
    assert stream.yielded == 2
    anyio.run(client.aclose)


def test_fetch_maps_unexpected_local_processing_failure_per_url():
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"markdown": "content"})
        )
    )
    extractor = _extractor(client=client)

    async def fail(*_args):
        raise TypeError("broken parser")

    extractor._outcome_from_payload = fail

    outcomes = anyio.run(
        extractor.fetch,
        ["https://a.test"],
        frozenset({"markdown"}),
        False,
        REQUESTED_PAGE,
    )

    assert outcomes[0].code == FetchOutcomeCode.LOCAL_PROCESSING_FAILURE
    anyio.run(client.aclose)


def test_process_owned_concurrency_is_shared_across_extract_calls(monkeypatch):
    active = 0
    peak = 0

    async def handler(req):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await anyio.sleep(0.02)
        active -= 1
        url = json.loads(req.content)["urls"][0]
        return httpx.Response(200, json={"markdown": "content", "url": url})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    extractor = _extractor(client=client, concurrency=1)

    async def exercise():
        await asyncio.gather(
            extractor.extract(["https://a.test/1"]),
            extractor.extract(["https://b.test/1"]),
        )

    anyio.run(exercise)

    assert peak == 1
    anyio.run(client.aclose)


def test_dead_page_extraction_helpers_are_removed():
    for name in ("_page_from_payload", "_page_from_item", "_result_items"):
        assert not hasattr(Crawl4aiExtractor, name)


@pytest.mark.parametrize("respects_robots", (True, False))
def test_check_robots_txt_option_overrides_default_without_changing_identity(respects_robots):
    url = "https://a.test/robots.txt"
    crawl4ai = StubbedCrawl4ai()
    extractor = stubbed_extractor(crawl4ai, respect_robots_txt=respects_robots)
    options = FetchOptions(identity=FetchIdentity.SITE_CRAWLER, check_robots_txt=False)

    outcomes = anyio.run(extractor.fetch, [url], MARKDOWN, False, options)

    assert outcomes[0].code == FetchOutcomeCode.CONTENT
    assert crawl4ai.urls_by_identity() == {crawler(False): [url]}


def test_before_dispatch_runs_inside_concurrency_slots_right_before_http_send():
    first, second = "https://a.test/1", "https://a.test/2"
    crawl4ai = StubbedCrawl4ai(seconds={first: 5, second: 1})
    extractor = stubbed_extractor(crawl4ai, concurrency=1, per_host_concurrency=1, timeout_s=25)
    hook_times = {}

    async def before_dispatch(url: str) -> None:
        hook_times[url] = asyncio.get_running_loop().time()
        await asyncio.sleep(1)

    options = FetchOptions(
        identity=FetchIdentity.SITE_CRAWLER,
        before_dispatch=before_dispatch,
    )

    outcomes, _ended_at = run_in_virtual_time(
        extractor.fetch,
        [first, second],
        MARKDOWN,
        False,
        options,
    )

    assert [outcome.code for outcome in outcomes] == [FetchOutcomeCode.CONTENT] * 2
    assert hook_times == {first: 0, second: 6}
    assert crawl4ai.sent_at == {first: 1, second: 7}


def test_before_dispatch_rechecks_remaining_time_before_sending():
    url = "https://a.test/slow-hook"
    crawl4ai = StubbedCrawl4ai()
    extractor = stubbed_extractor(crawl4ai, concurrency=1, timeout_s=10)

    async def slow_hook(_url: str) -> None:
        await asyncio.sleep(8.5)

    options = FetchOptions(
        identity=FetchIdentity.SITE_CRAWLER,
        before_dispatch=slow_hook,
    )

    outcomes, _ended_at = run_in_virtual_time(
        extractor.fetch,
        [url],
        MARKDOWN,
        False,
        options,
    )

    assert outcomes[0].code == FetchOutcomeCode.CAPACITY_UNAVAILABLE
    assert crawl4ai.payloads == []
