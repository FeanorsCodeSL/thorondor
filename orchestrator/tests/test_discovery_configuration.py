import re
import time
from pathlib import Path

import httpx
import pytest
import yaml

from orchestrator.models import SearchRequest
from orchestrator.pipeline import build_deps_from_settings, run_search
from orchestrator.settings import load_settings
from orchestrator.tests.searxng_stub import (
    QUESTION,
    StubbedEngine,
    StubbedSearxng,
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
def start_service(monkeypatch, tmp_path, searxng):
    class StubbedAsyncClient(httpx.AsyncClient):
        def __init__(self, *_args, **_kwargs):
            super().__init__(transport=httpx.MockTransport(searxng))

    monkeypatch.setattr(httpx, "AsyncClient", StubbedAsyncClient)
    load_shipped_settings(monkeypatch, (".env.example",))
    monkeypatch.setenv("DISCOVERY_STATE_PATH", str(tmp_path / "state" / "discovery.sqlite3"))

    def start(**values: str):
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        return build_deps_from_settings(load_settings())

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
