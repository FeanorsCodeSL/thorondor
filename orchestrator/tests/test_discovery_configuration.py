import contextlib
import re
import time
from dataclasses import replace
from ipaddress import ip_address
from pathlib import Path

import anyio
import httpx
import pytest
import yaml

from orchestrator import fakes
from orchestrator.models import SearchRequest
from orchestrator.pipeline import SearchDependencyUnavailable, run_search
from orchestrator.pipeline_seams import build_deps_from_settings
from orchestrator.settings import load_settings
from orchestrator.tests.crawl4ai_stub import RESULT_PAGE_ADDRESS
from orchestrator.tests.duckduckgo_stub import (
    BROWSER_BACKUP,
    opened_result_pages,
    page_of,
    shown,
    stubbed_browser_page,
)
from orchestrator.tests.searxng_stub import (
    CLOCK_TOLERANCE_S,
    NEVER,
    QUESTION,
    StubbedEngine,
    StubbedSearxng,
    on_topic,
    urls_of,
    web_result,
)
from orchestrator.tests.test_settings import load_shipped_settings
from orchestrator.tests.virtual_time import run_in_virtual_time

DESIGNED_SOURCES = {
    "mwmbl",
    "keenable",
    "duckduckgo",
    "yahoo",
    "seznam",
    "bing",
    "stackoverflow",
    "github",
    "mdn",
    "arxiv",
    "wikipedia",
}
SUSPENDED_TIMES = {
    "SearxEngineAccessDenied",
    "SearxEngineCaptcha",
    "SearxEngineTooManyRequests",
    "cf_SearxEngineCaptcha",
    "cf_SearxEngineAccessDenied",
    "recaptcha_SearxEngineCaptcha",
}
PRIVATE_HOST = "intranet.test"
FOUND_BY_THE_BROWSER = on_topic("browser", QUESTION, 3)
SEARXNG_IMAGE_COPIES = (
    ".env.example",
    ".env.production.example",
    "thorondor_cli/templates/env.example",
    "thorondor_cli/templates/env.production.example",
)


@pytest.fixture
def searxng_settings():
    return yaml.safe_load(Path("searxng/settings.yml").read_text(encoding="utf-8"))


def test_searxng_settings_contain_exactly_the_designed_sources(searxng_settings):
    kept = searxng_settings["use_default_settings"]["engines"]["keep_only"]
    defined = [engine["name"] for engine in searxng_settings["engines"]]

    assert sorted(kept) == sorted(DESIGNED_SOURCES)
    assert set(defined) <= DESIGNED_SOURCES
    assert len(defined) == len(set(defined))


def test_searxng_settings_hold_no_key(searxng_settings):
    fields = {field for engine in searxng_settings["engines"] for field in engine}

    assert not [field for field in fields if re.search("key|token|auth|secret|password", field)]


def test_searxng_settings_leave_every_rest_to_thorondor(searxng_settings):
    search = searxng_settings["search"]

    assert search["suspended_times"] == dict.fromkeys(SUSPENDED_TIMES, 0)
    assert search["ban_time_on_fail"] == 0
    assert search["max_ban_time_on_fail"] == 0


def test_searxng_settings_name_the_language_and_the_contact(searxng_settings):
    assert searxng_settings["search"]["default_lang"] == "en"
    assert searxng_settings["ui"]["default_locale"] == "en"
    assert (
        searxng_settings["general"]["contact_url"] == "https://github.com/FeanorsCodeSL/thorondor"
    )
    assert "json" in searxng_settings["search"]["formats"]


def test_wikipedia_is_the_full_text_search(searxng_settings):
    [wikipedia] = [
        engine for engine in searxng_settings["engines"] if engine["name"] == "wikipedia"
    ]

    assert (wikipedia["engine"], wikipedia["search_type"]) == ("mediawiki", "text")
    assert wikipedia["language_support"] is True


def test_every_copy_of_the_searxng_image_names_the_same_digest():
    digests = {
        path: re.findall(
            r"searxng/searxng@(sha256:[0-9a-f]{64})", Path(path).read_text(encoding="utf-8")
        )
        for path in SEARXNG_IMAGE_COPIES
    }

    assert all(len(found) == 1 for found in digests.values()), digests
    assert len({found[0] for found in digests.values()}) == 1, digests


@pytest.mark.parametrize(
    "path",
    [
        "docker-compose.yml",
        "docker-compose.production.yml",
        "thorondor_cli/assets/docker-compose.yml",
    ],
)
def test_every_stack_reads_the_searxng_image_from_the_env_file(path):
    services = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["services"]

    assert services["searxng"]["image"] == "${THORONDOR_SEARXNG_IMAGE}"


@pytest.fixture
def searxng():
    stub = StubbedSearxng()
    for number, engine in enumerate(stub.engines.values()):
        engine.results = [
            web_result(f"https://93.184.216.34/{number}/{index}", QUESTION) for index in range(5)
        ]
    yield stub
    assert stub.violations == []


@pytest.fixture
def crawl4ai():
    return stubbed_browser_page(shown(page_of(FOUND_BY_THE_BROWSER)))


@pytest.fixture
def http_clients():
    return []


@pytest.fixture
def start_service(monkeypatch, tmp_path, searxng, crawl4ai, http_clients):
    async def answer(request):
        return await (crawl4ai if request.url.host == "crawl4ai" else searxng)(request)

    class StubbedAsyncClient(httpx.AsyncClient):
        def __init__(self, *_args, **_kwargs):
            super().__init__(transport=httpx.MockTransport(answer))
            http_clients.append(self)

    monkeypatch.setattr(httpx, "AsyncClient", StubbedAsyncClient)
    monkeypatch.setattr(
        "orchestrator.url_safety.resolve_host_ips",
        lambda host: [ip_address("10.0.0.7" if host == PRIVATE_HOST else "93.184.216.34")],
    )
    load_shipped_settings(monkeypatch, (".env.example",))
    monkeypatch.setenv("DISCOVERY_STATE_PATH", str(tmp_path / "state" / "discovery.sqlite3"))

    def start(**values: str):
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        return replace(
            build_deps_from_settings(load_settings()),
            chunker=fakes.FakeChunker(),
            reranker=fakes.FakeReranker(),
        )

    return start


def search_once(deps):
    response, _ = run_in_virtual_time(run_search, SearchRequest(query=QUESTION), deps)
    return response


def test_shipped_configuration_searches_without_a_key(searxng, start_service):
    settings = load_settings()

    response = search_once(start_service())

    assert settings.searxng_api_key is None
    assert searxng.asked_sources() == [{"mwmbl", "duckduckgo", "yahoo"}]
    assert response.stats.urls_discovered == 15


def test_restarted_service_keeps_the_rest_of_an_engine(searxng, start_service):
    searxng.engines["duckduckgo"].failure = "CAPTCHA"
    search_once(start_service())
    searxng.engines["duckduckgo"].failure = None

    response = search_once(start_service())

    assert "duckduckgo" not in searxng.requests[-1].sources
    assert [item.engine for item in response.stats.resting_engines] == ["duckduckgo"]


def test_source_settings_reach_the_search(searxng, start_service):
    searxng.engines["own-api"] = StubbedEngine(results=searxng.engines["bing"].results)

    search_once(start_service(DISCOVERY_OPEN_SOURCES="own-api,keenable", DISCOVERY_ENGINES="bing"))

    assert searxng.asked_sources()[0] == {"own-api", "keenable", "bing"}


def test_rest_setting_reaches_the_schedule(searxng, start_service):
    searxng.engines["yahoo"].failure = "access denied"
    before = time.time()

    response = search_once(start_service(DISCOVERY_REST_S="60,120,180"))

    [resting] = response.stats.resting_engines
    assert before + 60 <= resting.rest_ends_at.timestamp() <= time.time() + 60


def test_pause_setting_reaches_the_schedule(start_service):
    deps = start_service(DISCOVERY_ENGINE_PAUSE_S="500")
    search_once(deps)

    reservation, _ = run_in_virtual_time(deps.source_schedule.reserve, ["yahoo"], 400)

    assert reservation is None


def cited_urls(response):
    return {citation.url for citation in response.citations}


def test_shipped_configuration_asks_the_browser_when_searxng_is_stopped(
    searxng, crawl4ai, start_service
):
    searxng.is_down = True

    response = search_once(start_service())

    assert len(opened_result_pages(crawl4ai)) == 1
    assert cited_urls(response) == urls_of(FOUND_BY_THE_BROWSER)


@pytest.mark.parametrize("is_enabled", [True, False])
def test_browser_backup_setting_decides_whether_the_browser_is_a_source(
    searxng, crawl4ai, start_service, is_enabled
):
    for name in ("duckduckgo", "yahoo", "seznam"):
        del searxng.engines[name]
    searxng.engines["mwmbl"].results = searxng.engines["mwmbl"].results[:2]
    deps = start_service(DISCOVERY_BROWSER_BACKUP_ENABLED=str(is_enabled).lower())

    response = search_once(deps)

    names = {source.name for source in deps.source_schedule.sources}
    assert len(opened_result_pages(crawl4ai)) == is_enabled
    assert (BROWSER_BACKUP in names) is is_enabled
    assert {item.engine for item in response.stats.engine_contributions} == (
        {"mwmbl", BROWSER_BACKUP} if is_enabled else {"mwmbl"}
    )


def test_search_fails_when_searxng_is_stopped_and_the_backup_is_off(
    searxng, crawl4ai, start_service
):
    searxng.is_down = True

    with pytest.raises(SearchDependencyUnavailable):
        search_once(start_service(DISCOVERY_BROWSER_BACKUP_ENABLED="false"))

    assert crawl4ai.addresses == []


def test_service_without_the_backup_leaves_the_whole_time_to_searxng(searxng, start_service):
    for engine in searxng.engines.values():
        engine.seconds = NEVER
    deps = start_service(DISCOVERY_BROWSER_BACKUP_ENABLED="false")

    async def scenario():
        with contextlib.suppress(SearchDependencyUnavailable):
            await run_search(SearchRequest(query=QUESTION), deps)

    _, ended_at = run_in_virtual_time(scenario)

    assert ended_at == pytest.approx(30, abs=CLOCK_TOLERANCE_S)


@pytest.mark.parametrize(
    "lists",
    [
        {"DOMAIN_BLOCKLIST": "duckduckgo.com"},
        {
            "ALLOWLIST_ONLY": "true",
            "DOMAIN_ALLOWLIST": ",".join(f"browser-{index}.test" for index in range(3)),
        },
    ],
    ids=["blocklist", "allowlist"],
)
def test_domain_lists_do_not_refuse_the_result_page(searxng, crawl4ai, start_service, lists):
    searxng.is_down = True
    crawl4ai.answers = {
        RESULT_PAGE_ADDRESS: shown(
            page_of(FOUND_BY_THE_BROWSER), redirected_url=f"{RESULT_PAGE_ADDRESS}?q=heat&t=h_"
        )
    }

    response = search_once(start_service(**lists))

    assert cited_urls(response) == urls_of(FOUND_BY_THE_BROWSER)


def test_domain_lists_decide_about_the_results_of_the_browser(searxng, crawl4ai, start_service):
    searxng.is_down = True

    response = search_once(start_service(DOMAIN_BLOCKLIST="browser-0.test"))

    assert cited_urls(response) == urls_of(FOUND_BY_THE_BROWSER[1:])
    assert FOUND_BY_THE_BROWSER[0]["url"] not in crawl4ai.addresses


def test_result_of_the_browser_at_a_private_address_is_not_opened(
    searxng, crawl4ai, start_service
):
    searxng.is_down = True
    private = web_result(f"https://{PRIVATE_HOST}/heat", QUESTION)
    crawl4ai.answers = {
        RESULT_PAGE_ADDRESS: shown(page_of([private, *FOUND_BY_THE_BROWSER]))
    }

    response = search_once(start_service())

    assert cited_urls(response) == urls_of(FOUND_BY_THE_BROWSER)
    assert private["url"] not in crawl4ai.addresses


def test_result_page_that_leads_to_a_private_address_is_not_read(
    searxng, crawl4ai, start_service
):
    searxng.is_down = True
    crawl4ai.answers = {
        RESULT_PAGE_ADDRESS: shown(
            page_of(FOUND_BY_THE_BROWSER), redirected_url=f"https://{PRIVATE_HOST}/"
        )
    }

    with pytest.raises(SearchDependencyUnavailable):
        search_once(start_service())

    assert crawl4ai.addresses == [RESULT_PAGE_ADDRESS]


def test_service_that_stops_closes_every_http_client(start_service, http_clients):
    deps = build_deps_from_settings(load_settings())

    anyio.run(deps.aclose)

    assert http_clients
    assert all(client.is_closed for client in http_clients)
