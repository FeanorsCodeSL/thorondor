import re

import anyio
import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

import orchestrator.app as appmod
import orchestrator.mcp_server as mcpmod
from orchestrator.tests.discovery_stub import discovery_deps, make_schedule, refuse
from orchestrator.tests.searxng_stub import QUESTION, StubbedSearxng
from orchestrator.tests.virtual_time import run_in_virtual_time

TOPICS = {"general", "code", "science"}
GENERAL_SOURCES = {"mwmbl", "duckduckgo", "yahoo"}
CODE_SOURCES = {"stackoverflow", "github", "mdn"}
SCIENCE_SOURCES = {"arxiv", "wikipedia"}
UNKNOWN_TOPICS = ["finance", "", "Code"]


@pytest.fixture
def searxng():
    stub = StubbedSearxng()
    yield stub
    assert stub.violations == []


@pytest.fixture
def schedule(tmp_path):
    return make_schedule(tmp_path / "discovery-state.sqlite3")


@pytest.fixture(autouse=True)
def service(monkeypatch, searxng, schedule):
    deps = discovery_deps(searxng, schedule)
    monkeypatch.setattr(appmod, "deps", deps)
    monkeypatch.setattr(mcpmod, "deps_override", deps)


async def _post_search(**fields: object) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=appmod.app),
        base_url="http://testserver",
    ) as client:
        return await client.post("/v1/search", json={"query": QUESTION, **fields})


async def _over_rest(**fields: object) -> dict:
    return (await _post_search(**fields)).json()


async def _over_mcp(**fields: object) -> dict:
    result = await mcpmod.mcp.call_tool("web_search", {"query": QUESTION, **fields})
    return result.structured_content


def _in_virtual_time(call, **fields: object):
    async def exercise():
        return await call(**fields)

    return run_in_virtual_time(exercise)[0]


@pytest.mark.parametrize("search", [_over_rest, _over_mcp], ids=["rest", "mcp"])
@pytest.mark.parametrize(
    ("fields", "topic_sources"),
    [
        pytest.param({}, set(), id="no topic"),
        pytest.param({"topic": "general"}, set(), id="general"),
        pytest.param({"topic": "code"}, CODE_SOURCES, id="code"),
        pytest.param({"topic": "science"}, SCIENCE_SOURCES, id="science"),
    ],
)
def test_search_asks_the_sources_of_its_topic_beside_the_general_ones(
    searxng, search, fields, topic_sources
):
    body = _in_virtual_time(search, **fields)

    assert [
        (request.query, set(request.sources), request.time_range) for request in searxng.requests
    ] == [(QUESTION, GENERAL_SOURCES | topic_sources, None)]
    assert {item["engine"] for item in body["stats"]["engine_contributions"]} == (
        GENERAL_SOURCES | topic_sources
    )


def test_null_topic_over_mcp_is_no_topic(searxng):
    _in_virtual_time(_over_mcp, topic=None)

    assert searxng.asked_sources() == [GENERAL_SOURCES]


@pytest.mark.parametrize("topic", [*UNKNOWN_TOPICS, None])
def test_rest_refuses_a_topic_it_does_not_know(searxng, topic):
    response = _in_virtual_time(_post_search, topic=topic)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "topic"]]
    assert searxng.paths == []


@pytest.mark.parametrize("topic", UNKNOWN_TOPICS)
def test_mcp_refuses_a_topic_it_does_not_know_with_its_argument_error(searxng, topic):
    with pytest.raises(ToolError, match="topic"):
        _in_virtual_time(_over_mcp, topic=topic)

    assert searxng.paths == []


def test_topic_with_freshness_asks_only_sources_that_support_a_time_range(searxng):
    searxng.engines["mdn"].time_range_support = True

    _in_virtual_time(_over_rest, topic="code", freshness="week")

    assert [(set(request.sources), request.time_range) for request in searxng.requests] == [
        ({"duckduckgo", "yahoo", "mdn"}, "week")
    ]


def test_resting_and_missing_topic_sources_cost_the_general_sources_nothing(searxng, schedule):
    del searxng.engines["github"]

    async def scenario():
        await refuse(schedule, "stackoverflow")
        return await _over_rest(topic="code")

    body, _ = run_in_virtual_time(scenario)

    assert [(request.started_at, set(request.sources)) for request in searxng.requests] == [
        (0, GENERAL_SOURCES | {"mdn"})
    ]
    assert body["stats"]["discovery_status"] == "ok"
    assert body["passages"]


def test_web_search_describes_each_topic():
    tools = {tool.name: tool for tool in anyio.run(mcpmod.mcp.list_tools)}

    sentence = re.search(r"\btopic\b[^.]*", tools["web_search"].description)

    assert sentence, "the description does not name the argument"
    assert TOPICS <= set(re.findall(r"\w+", sentence[0]))
