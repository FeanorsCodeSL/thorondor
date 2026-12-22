import asyncio
import json

import anyio
from fastapi.testclient import TestClient
import httpx
import pytest

import orchestrator.app as appmod
from orchestrator import fakes
from orchestrator.clients.chunker_client import ChunkerClient
from orchestrator.models import SearchRequest
from orchestrator.pipeline import SearchDependencyUnavailable, run_search
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import DiscoveryOutcome, DiscoveryResult, Page
from orchestrator.url_identity import build_document_identity

MAX_SENT_CHARS = 200_000
CHUNK_TIMEOUT_S = 45.0


class _PagesByName(fakes.FakeDiscovery):
    def __init__(self, texts):
        self._texts = {f"https://{name}.test/article": text for name, text in texts.items()}

    async def search(self, _query, _sources, _freshness=None):
        return DiscoveryOutcome(
            [
                DiscoveryResult(url, url, "snippet", "fake", 1.0 - index * 0.01)
                for index, url in enumerate(self._texts)
            ],
            [],
        )

    async def extract(self, urls):
        return [Page(url, url, self._texts[url]) for url in urls]


async def _never():
    await asyncio.Event().wait()


async def _answer_by_text(request):
    text = json.loads(request.content)["text"]
    if text.startswith("slow"):
        await _never()
    if text.startswith("refused"):
        return httpx.Response(500)
    if text.startswith("lost"):
        raise httpx.RemoteProtocolError("connection lost")
    if text.startswith("malformed"):
        return httpx.Response(200, json={"chunks": [{"token_count": 1}]})
    excerpt = text[:20].rstrip()
    return httpx.Response(
        200,
        json={
            "chunks": [
                {
                    "text": excerpt,
                    "token_count": len(excerpt.split()),
                    "position": 0,
                    "start_index": 0,
                    "end_index": len(excerpt),
                    "verbatim": True,
                }
            ],
            "chunk_strategy": "cluster-semantic-dp",
            "embedding_degraded": False,
        },
    )


def _deps(texts, timeout_s=CHUNK_TIMEOUT_S):
    pages = _PagesByName(texts)
    return fakes.deps(
        discovery=pages,
        extractor=pages,
        chunker=ChunkerClient(
            "http://chunker:8000",
            client=httpx.AsyncClient(transport=httpx.MockTransport(_answer_by_text)),
            timeout_s=timeout_s,
        ),
    )


def test_search_answers_with_the_pages_that_were_split_before_the_deadline():
    deps = _deps({"one": "first good page", "two": "slow page", "three": "second good page"})

    response, _elapsed_s = run_in_virtual_time(run_search, SearchRequest(query="x"), deps)

    assert sorted(passage.text for passage in response.passages) == [
        "first good page",
        "second good page",
    ]
    assert response.stats.chunks_produced == 2
    assert response.stats.pages_after_dedup == 3
    assert response.stats.pages_unchunked == 1
    assert response.stats.reason is None


def test_search_keeps_the_page_beside_a_slow_a_refused_and_a_malformed_one():
    deps = _deps(
        {
            "one": "slow page",
            "two": "refused page",
            "three": "malformed page",
            "four": "good page",
        }
    )

    response, _elapsed_s = run_in_virtual_time(run_search, SearchRequest(query="x"), deps)

    assert [passage.text for passage in response.passages] == ["good page"]
    assert response.stats.pages_unchunked == 3


@pytest.mark.parametrize(
    ("texts", "reason"),
    [
        (["slow page"], "chunker_timeout"),
        (["slow page", "refused page", "malformed page"], "chunker_timeout"),
        (["refused page", "lost page", "malformed page"], "chunker_unavailable"),
    ],
    ids=["only slow", "slow among broken", "only broken"],
)
def test_search_fails_with_the_reason_when_no_page_was_split(texts, reason):
    deps = _deps({f"page{index}": text for index, text in enumerate(texts)})

    with pytest.raises(SearchDependencyUnavailable) as exc_info:
        run_in_virtual_time(run_search, SearchRequest(query="x"), deps)

    assert exc_info.value.dependency == "chunker"
    assert exc_info.value.reason == reason


def test_pages_that_differ_only_after_the_cut_stay_two_pages():
    shared = "shared opening\n\n" + "word " * 45_000
    texts = {"one": shared + "first ending", "two": shared + "second ending"}

    response = anyio.run(run_search, SearchRequest(query="x"), _deps(texts))

    assert len(shared) > MAX_SENT_CHARS
    assert response.stats.pages_after_dedup == 2
    assert response.stats.pages_deduped == 0
    assert response.stats.pages_shortened == 2
    assert {citation.url: citation.document_id for citation in response.citations} == {
        url: build_document_identity(url, texts[name]).document_id
        for name, url in (
            ("one", "https://one.test/article"),
            ("two", "https://two.test/article"),
        )
    }


@pytest.mark.parametrize("route", ["/search", "/v1/search"])
def test_rest_answer_counts_shortened_and_unchunked_pages(monkeypatch, route):
    long_text = "long page\n\n" + "word " * 50_000
    deps = _deps({"one": "good page", "two": long_text, "three": "refused page"})
    monkeypatch.setattr(appmod, "deps", deps)

    response = TestClient(appmod.app).post(route, json={"query": "x"})

    assert response.status_code == 200
    assert len(response.json()["passages"]) == 2
    assert response.json()["stats"]["pages_shortened"] == 1
    assert response.json()["stats"]["pages_unchunked"] == 1


def test_rest_answer_without_losses_reports_zero(monkeypatch):
    monkeypatch.setattr(appmod, "deps", _deps({"one": "good page"}))

    stats = TestClient(appmod.app).post("/v1/search", json={"query": "x"}).json()["stats"]

    assert stats["pages_shortened"] == 0
    assert stats["pages_unchunked"] == 0


@pytest.mark.parametrize(
    ("text", "timeout_s", "reason"),
    [
        ("slow page", 0.01, "chunker_timeout"),
        ("refused page", CHUNK_TIMEOUT_S, "chunker_unavailable"),
    ],
)
def test_rest_answer_names_why_no_page_was_split(monkeypatch, text, timeout_s, reason):
    monkeypatch.setattr(appmod, "deps", _deps({"one": text}, timeout_s))

    response = TestClient(appmod.app).post("/v1/search", json={"query": "x"})

    assert response.status_code == 503
    assert response.json()["detail"] == {"dependency": "chunker", "reason": reason}
