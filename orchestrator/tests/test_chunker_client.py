import anyio
import asyncio
import json
import httpx
import pytest

from orchestrator.clients.chunker_client import ChunkerClient, ChunkerUnavailable
from orchestrator.observability import reset_request_id, set_request_id
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import Page
from orchestrator.url_identity import build_document_identity, evidence_id_for

MAX_SENT_CHARS = 200_000
CHUNK_TIMEOUT_S = 45.0


def test_flattens_chunks_with_provenance(monkeypatch):
    seen = {}

    def handler(req):
        request = json.loads(req.content)
        seen["metadata"] = request["metadata"]
        seen["source_type"] = request["source_type"]
        return httpx.Response(200, json={"chunks": [
            {
                "text": "chunk",
                "token_count": 2,
                "position": 0,
                "metadata": {
                    "source_url": "https://a.test",
                    "title": "A",
                    "source_id": 7,
                    "chunk_strategy": "cluster-semantic-greedy-token",
                    "embedding_degraded": True,
                },
            }
        ], "chunk_strategy": "cluster-semantic-greedy-token", "embedding_degraded": True})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(
        ChunkerClient("http://chunker:8000").chunk, [Page("https://a.test", "A", "md", 7)]
    ).chunks

    assert seen["metadata"]["source_id"] == 7
    assert seen["source_type"] == "ORCHESTRATOR_MARKDOWN"
    assert out[0].source_url == "https://a.test"
    assert out[0].title == "A"
    assert out[0].position == 0
    assert out[0].source_id == 7
    assert out[0].chunk_strategy == "cluster-semantic-greedy-token"
    assert out[0].embedding_degraded is True
    assert out[0].verbatim is False
    assert out[0].evidence_id is None


def test_exact_chunks_receive_document_evidence_identity_and_section_heading():
    document = (
        "# First\n\nAlpha evidence.\n\n"
        "```python\n# Not a section\nvalue = 1\n```\n\n"
        "## Second ###\n\nBeta evidence."
    )

    def handler(req):
        request = json.loads(req.content)
        code_heading = document.index("# Not a section")
        code_heading_end = document.index("\n", code_heading) + 1
        beta = document.index("Beta")
        return httpx.Response(
            200,
            json={
                "chunks": [
                    {
                        "text": document[:code_heading],
                        "token_count": 4,
                        "position": 0,
                        "start_index": 0,
                        "end_index": code_heading,
                        "verbatim": True,
                        "metadata": request["metadata"],
                    },
                    {
                        "text": document[code_heading:code_heading_end],
                        "token_count": 4,
                        "position": 1,
                        "start_index": code_heading,
                        "end_index": code_heading_end,
                        "verbatim": True,
                        "metadata": request["metadata"],
                    },
                    {
                        "text": document[beta:],
                        "token_count": 2,
                        "position": 2,
                        "start_index": beta,
                        "end_index": len(document),
                        "verbatim": True,
                        "metadata": request["metadata"],
                    }
                ],
                "chunk_strategy": "cluster-semantic-dp",
                "embedding_degraded": False,
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    page = Page(
        "https://requested.test/start",
        "Evidence",
        document,
        source_id=4,
        final_url="https://final.test/article",
    )

    chunks = anyio.run(ChunkerClient("http://chunker:8000", client=client).chunk, [page]).chunks

    assert len(chunks) == 3
    assert all(chunk.text == document[chunk.start_index:chunk.end_index] for chunk in chunks)
    assert all(chunk.verbatim is True for chunk in chunks)
    assert all(chunk.source_url == "https://final.test/article" for chunk in chunks)
    assert len({chunk.document_id for chunk in chunks}) == 1
    assert all(chunk.evidence_id for chunk in chunks)
    assert [chunk.section_heading for chunk in chunks] == ["First", "First", "Second"]


def test_mismatched_or_unmarked_chunks_cannot_receive_evidence_ids():
    responses = [
        {
            "text": "changed",
            "token_count": 1,
            "position": 0,
            "start_index": 0,
            "end_index": 5,
            "verbatim": True,
        },
        {
            "text": "Alpha",
            "token_count": 1,
            "position": 1,
            "start_index": 0,
            "end_index": 5,
        },
    ]
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={"chunks": responses}))
    )

    chunks = anyio.run(
        ChunkerClient("http://chunker:8000", client=client).chunk,
        [Page("https://a.test", "A", "Alpha evidence")],
    ).chunks

    assert len(chunks) == 2
    assert all(chunk.verbatim is False for chunk in chunks)
    assert all(chunk.start_index is None and chunk.end_index is None for chunk in chunks)
    assert all(chunk.evidence_id is None for chunk in chunks)


def test_non_200_raises(monkeypatch):
    transport = httpx.MockTransport(lambda req: httpx.Response(500, json={}))
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    with pytest.raises(ChunkerUnavailable):
        anyio.run(ChunkerClient("http://chunker:8000").chunk, [Page("u", "T", "md")])


def test_per_page_4xx_skips_page_and_continues(monkeypatch):
    def handler(req):
        source_url = json.loads(req.content)["metadata"]["source_url"]
        if source_url == "https://b.test":
            return httpx.Response(422, json={"detail": "bad page"})
        return httpx.Response(200, json={"chunks": [
            {
                "text": f"chunk for {source_url}",
                "token_count": 3,
                "position": 0,
                "metadata": {"source_url": source_url, "title": source_url},
            }
        ]})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    out = anyio.run(
        ChunkerClient("http://chunker:8000").chunk,
        [
            Page("https://a.test", "A", "md a"),
            Page("https://b.test", "B", "md b"),
            Page("https://c.test", "C", "md c"),
        ],
    )

    assert [chunk.source_url for chunk in out.chunks] == ["https://a.test", "https://c.test"]
    assert out.pages_unchunked == 1


def test_all_pages_rejected_by_chunker_is_an_explicit_dependency_failure():
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(422, json={"detail": "unsupported source type"})
        )
    )

    with pytest.raises(ChunkerUnavailable, match="all pages rejected with status 422"):
        anyio.run(
            ChunkerClient("http://chunker:8000", client=client).chunk,
            [
                Page("https://a.test", "A", "md a"),
                Page("https://b.test", "B", "md b"),
            ],
        )


def test_api_key_is_sent_as_bearer_header(monkeypatch):
    seen = {}

    def handler(req):
        seen["authorization"] = req.headers.get("authorization")
        return httpx.Response(200, json={"chunks": [{"text": "md", "token_count": 1}]})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    anyio.run(
        ChunkerClient("http://chunker:8000", api_key="secret").chunk,
        [Page("https://a.test", "A", "md")],
    )

    assert seen["authorization"] == "Bearer secret"


def test_request_id_is_forwarded(monkeypatch):
    seen = {}

    def handler(req):
        seen["request_id"] = req.headers.get("x-request-id")
        return httpx.Response(200, json={"chunks": [{"text": "md", "token_count": 1}]})

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: real_async_client(transport=transport))

    token = set_request_id("req-456")
    try:
        anyio.run(ChunkerClient("http://chunker:8000").chunk, [Page("https://a.test", "A", "md")])
    finally:
        reset_request_id(token)

    assert seen["request_id"] == "req-456"


def test_chunking_uses_bounded_concurrency_and_preserves_page_order():
    active = 0
    peak = 0

    async def handler(req):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        payload = json.loads(req.content)
        await anyio.sleep(0.01 if payload["metadata"]["source_url"].endswith("a") else 0)
        active -= 1
        return httpx.Response(
            200,
            json={
                "chunks": [
                    {
                        "text": payload["text"],
                        "token_count": 1,
                        "position": 0,
                    }
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    chunker = ChunkerClient(
        "http://chunker:8000",
        client=client,
        concurrency=2,
        timeout_s=1,
    )

    chunks = anyio.run(
        chunker.chunk,
        [Page("https://a.test/a", "A", "a"), Page("https://b.test/b", "B", "b")],
    ).chunks

    assert peak == 2
    assert [chunk.text for chunk in chunks] == ["a", "b"]
    anyio.run(client.aclose)


def test_chunk_stage_timeout_cancels_pending_work():
    cancelled = asyncio.Event()

    async def handler(_req):
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    chunker = ChunkerClient(
        "http://chunker:8000",
        client=client,
        concurrency=1,
        timeout_s=0.01,
    )

    with pytest.raises(ChunkerUnavailable) as exc_info:
        anyio.run(chunker.chunk, [Page("https://a.test", "A", "a")])

    assert exc_info.value.reason == "timeout"
    assert cancelled.is_set()
    anyio.run(client.aclose)


def test_chunk_concurrency_is_shared_across_calls():
    active = 0
    peak = 0

    async def handler(req):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await anyio.sleep(0.01)
        active -= 1
        payload = json.loads(req.content)
        return httpx.Response(
            200,
            json={"chunks": [{"text": payload["text"], "token_count": 1}]},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    chunker = ChunkerClient(
        "http://chunker:8000",
        client=client,
        concurrency=1,
        timeout_s=1,
    )

    async def exercise():
        await asyncio.gather(
            chunker.chunk([Page("https://a.test", "A", "a")]),
            chunker.chunk([Page("https://b.test", "B", "b")]),
        )

    anyio.run(exercise)

    assert peak == 1
    anyio.run(client.aclose)


def _chunk_items(text, count=1):
    return [
        {
            "text": text,
            "token_count": 1,
            "position": position,
            "start_index": 0,
            "end_index": len(text),
            "verbatim": True,
        }
        for position in range(count)
    ]


def _chunks_response(text):
    return httpx.Response(200, json={"chunks": _chunk_items(text)})


def _page(name):
    return Page(f"https://{name}.test/article", name, name)


def _client(handler, **options):
    return ChunkerClient(
        "http://chunker:8000",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        **options,
    )


async def _never():
    await asyncio.Event().wait()


def test_deadline_keeps_the_pages_that_were_split_in_time():
    sent = []
    cancelled = []

    async def handler(request):
        text = json.loads(request.content)["text"]
        sent.append(text)
        if text.startswith("stuck"):
            try:
                await _never()
            finally:
                cancelled.append(text)
        await asyncio.sleep(10)
        return _chunks_response(text)

    chunker = _client(handler, concurrency=2, timeout_s=CHUNK_TIMEOUT_S)
    names = ["first", "stuck-one", "second", "stuck-two", "waiting"]

    outcome, elapsed_s = run_in_virtual_time(chunker.chunk, [_page(name) for name in names])

    assert [chunk.text for chunk in outcome.chunks] == ["first", "second"]
    assert outcome.pages_unchunked == 3
    assert elapsed_s == CHUNK_TIMEOUT_S
    assert sent == ["first", "stuck-one", "second", "stuck-two"]
    assert sorted(cancelled) == ["stuck-one", "stuck-two"]


def _raise(error):
    raise error


BROKEN_ANSWERS = {
    "read timeout": lambda: _raise(httpx.ReadTimeout("slow")),
    "no connection": lambda: _raise(httpx.ConnectError("refused")),
    "connection lost": lambda: _raise(httpx.RemoteProtocolError("broken off")),
    "status 422": lambda: httpx.Response(422, json={"detail": "too long"}),
    "status 500": lambda: httpx.Response(500, text="Internal Server Error"),
    "status 503": lambda: httpx.Response(503),
    "not JSON": lambda: httpx.Response(200, text="<html></html>"),
    "not an object": lambda: httpx.Response(200, json=[]),
    "chunks is not a list": lambda: httpx.Response(200, json={"chunks": "none"}),
    "chunk is not an object": lambda: httpx.Response(
        200, json={"chunks": [*_chunk_items("broken"), "chunk"]}
    ),
    "chunk without text": lambda: httpx.Response(
        200, json={"chunks": [*_chunk_items("broken"), {"token_count": 1}]}
    ),
    "chunk with null text": lambda: httpx.Response(
        200, json={"chunks": [*_chunk_items("broken"), {"text": None, "token_count": 1}]}
    ),
    "chunk without size": lambda: httpx.Response(
        200, json={"chunks": [*_chunk_items("broken"), {"text": "broken"}]}
    ),
    "chunk with unreadable size": lambda: httpx.Response(
        200, json={"chunks": [*_chunk_items("broken"), {"text": "broken", "token_count": "many"}]}
    ),
}


@pytest.mark.parametrize("broken_answer", BROKEN_ANSWERS.values(), ids=BROKEN_ANSWERS)
def test_page_with_a_broken_answer_costs_only_itself(broken_answer):
    def handler(request):
        text = json.loads(request.content)["text"]
        return broken_answer() if text == "broken" else _chunks_response(text)

    outcome = anyio.run(
        _client(handler, concurrency=1).chunk,
        [_page("first"), _page("broken"), _page("last")],
    )

    assert [chunk.text for chunk in outcome.chunks] == ["first", "last"]
    assert outcome.pages_unchunked == 1


@pytest.mark.parametrize("broken_answer", BROKEN_ANSWERS.values(), ids=BROKEN_ANSWERS)
def test_call_fails_when_every_page_has_a_broken_answer(broken_answer):
    with pytest.raises(ChunkerUnavailable):
        anyio.run(
            _client(lambda _request: broken_answer()).chunk, [_page("first"), _page("last")]
        )


async def _slow_refused_or_malformed(request):
    text = json.loads(request.content)["text"]
    if text == "slow":
        await _never()
    if text == "refused":
        return httpx.Response(500)
    if text == "malformed":
        return httpx.Response(200, json={"chunks": None})
    return _chunks_response(text)


def test_slow_refused_and_malformed_pages_leave_the_passages_of_the_fourth():
    chunker = _client(_slow_refused_or_malformed, timeout_s=CHUNK_TIMEOUT_S)
    names = ["slow", "refused", "malformed", "good"]

    outcome, _elapsed_s = run_in_virtual_time(chunker.chunk, [_page(name) for name in names])

    assert [chunk.text for chunk in outcome.chunks] == ["good"]
    assert outcome.pages_unchunked == 3


def test_call_fails_with_timeout_when_the_deadline_ends_it_without_chunks():
    chunker = _client(_slow_refused_or_malformed, timeout_s=CHUNK_TIMEOUT_S)
    pages = [_page(name) for name in ("slow", "refused", "malformed")]

    with pytest.raises(ChunkerUnavailable) as exc_info:
        run_in_virtual_time(chunker.chunk, pages)

    assert exc_info.value.reason == "timeout"


def test_call_without_chunks_before_the_deadline_is_no_timeout():
    chunker = _client(_slow_refused_or_malformed, timeout_s=CHUNK_TIMEOUT_S)

    with pytest.raises(ChunkerUnavailable) as exc_info:
        run_in_virtual_time(chunker.chunk, [_page("refused"), _page("malformed")])

    assert exc_info.value.reason != "timeout"


def test_answered_page_without_chunks_counts_as_unchunked():
    def handler(request):
        text = json.loads(request.content)["text"]
        return _chunks_response(text) if text == "good" else httpx.Response(200, json={"chunks": []})

    outcome = anyio.run(_client(handler).chunk, [_page("blank"), _page("good")])

    assert [chunk.text for chunk in outcome.chunks] == ["good"]
    assert outcome.pages_unchunked == 1


def test_pages_answered_without_chunks_are_an_empty_success():
    outcome = anyio.run(
        _client(lambda _request: httpx.Response(200, json={"chunks": []})).chunk,
        [_page("first"), _page("last")],
    )

    assert outcome.chunks == []
    assert outcome.pages_unchunked == 2


def test_call_fails_when_the_only_answered_page_has_no_chunks():
    def handler(request):
        text = json.loads(request.content)["text"]
        return httpx.Response(200, json={"chunks": []}) if text == "blank" else httpx.Response(500)

    with pytest.raises(ChunkerUnavailable) as exc_info:
        anyio.run(_client(handler).chunk, [_page("blank"), _page("refused")])

    assert exc_info.value.reason != "timeout"


def test_cancelled_call_stops_its_open_requests():
    open_requests = []
    cancelled = []

    async def handler(request):
        text = json.loads(request.content)["text"]
        open_requests.append(text)
        try:
            await _never()
        finally:
            cancelled.append(text)

    async def exercise():
        chunker = _client(handler, timeout_s=CHUNK_TIMEOUT_S)
        call = asyncio.create_task(chunker.chunk([_page("first"), _page("second")]))
        while len(open_requests) < 2:
            await asyncio.sleep(0)
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call

    run_in_virtual_time(exercise)

    assert sorted(cancelled) == ["first", "second"]


def _send(document):
    sent = []

    def handler(request):
        text = json.loads(request.content)["text"]
        sent.append(text)
        return _chunks_response(text[:5])

    outcome = anyio.run(
        _client(handler).chunk, [Page("https://long.test/article", "Long", document)]
    )
    return sent[0], outcome


@pytest.mark.parametrize(
    "document",
    [
        "short text",
        ("a" * 99 + "\n\n") * 1_980 + "b" * 20,
        "é" * MAX_SENT_CHARS,
    ],
    ids=["short", "at the limit with paragraphs", "at the limit with multi-byte characters"],
)
def test_text_up_to_the_limit_is_sent_whole(document):
    sent, outcome = _send(document)

    assert len(document) <= MAX_SENT_CHARS
    assert sent == document
    assert outcome.pages_shortened == 0


@pytest.mark.parametrize(
    ("kept", "rest"),
    [
        ("first\n\n" + "s" * 100_000, "\n\n" + "third part " * 10_000),
        ("a" * (MAX_SENT_CHARS - 2), "\n\nb"),
        ("a" * 150_000, "\n\n" + "b" * MAX_SENT_CHARS + "\n\nc"),
        ("a" * 150_000, "\r\n\r\n" + "third part " * 20_000),
    ],
    ids=[
        "last of several breaks before later white space",
        "break that ends at the limit",
        "break after the limit is ignored",
        "break with carriage returns",
    ],
)
def test_longer_text_is_cut_at_the_last_paragraph_break(kept, rest):
    document = kept + rest

    sent, outcome = _send(document)

    assert len(document) > MAX_SENT_CHARS
    assert document.startswith(sent)
    assert sent.rstrip() == kept
    assert outcome.pages_shortened == 1


@pytest.mark.parametrize(
    ("kept", "rest"),
    [
        ("word " * 39_999 + "word", " word"),
        ("a" * 1_000 + "\n" + "b" * 1_000, "\n" + "c" * MAX_SENT_CHARS),
        ("a" * 1_000, "\t" + "b" * MAX_SENT_CHARS + " c"),
    ],
    ids=["white space ends at the limit", "single line break", "white space after the limit is ignored"],
)
def test_longer_text_without_paragraphs_is_cut_at_the_last_white_space(kept, rest):
    document = kept + rest

    sent, outcome = _send(document)

    assert len(document) > MAX_SENT_CHARS
    assert document.startswith(sent)
    assert sent.rstrip() == kept
    assert outcome.pages_shortened == 1


def test_short_introduction_does_not_replace_the_long_block_after_it():
    rows = "| cell | value |\n" * 20_000

    sent, outcome = _send("Introduction.\n\n" + rows)

    assert MAX_SENT_CHARS - len("| cell | value |\n") <= len(sent) <= MAX_SENT_CHARS
    assert outcome.pages_shortened == 1


@pytest.mark.parametrize("rest", ["b", " b", "\n\nb"], ids=["none", "space", "paragraph"])
def test_longer_text_without_white_space_before_the_limit_is_cut_at_the_limit(rest):
    sent, outcome = _send("a" * MAX_SENT_CHARS + rest)

    assert sent == "a" * MAX_SENT_CHARS
    assert outcome.pages_shortened == 1


def test_shortened_page_keeps_the_identity_and_offsets_of_its_full_text():
    document = "First paragraph.\n\n" + "word " * 20_000 + "evidence\n\n" + "tail " * 40_000
    start = document.index("evidence")
    end = start + len("evidence")
    metadata = {}

    def handler(request):
        metadata.update(json.loads(request.content)["metadata"])
        return httpx.Response(
            200,
            json={
                "chunks": [
                    {
                        "text": "evidence",
                        "token_count": 1,
                        "start_index": start,
                        "end_index": end,
                        "verbatim": True,
                    }
                ]
            },
        )

    page = Page("https://long.test/article", "Long", document)
    outcome = anyio.run(_client(handler).chunk, [page])

    identity = build_document_identity(page.url, document)
    assert metadata["document_id"] == identity.document_id
    assert metadata["cleaned_markdown_sha256"] == identity.cleaned_markdown_sha256
    chunk = outcome.chunks[0]
    assert outcome.pages_shortened == 1
    assert chunk.verbatim is True
    assert (chunk.start_index, chunk.end_index) == (start, end)
    assert chunk.document_id == identity.document_id
    assert chunk.cleaned_markdown_sha256 == identity.cleaned_markdown_sha256
    assert chunk.evidence_id == evidence_id_for(
        page.url, identity.cleaned_markdown_sha256, start, end
    )
