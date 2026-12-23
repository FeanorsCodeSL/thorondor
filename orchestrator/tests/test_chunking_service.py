import asyncio
import hashlib
import json

import anyio
import httpx
import numpy as np
import pytest

from orchestrator.chunking.base import ChunkResult
from orchestrator.chunking.cluster_semantic import ClusterSemanticChunker
from orchestrator.chunking.embedding_client import EmbeddingClient
from orchestrator.chunking.service import (
    MAX_CHUNK_TEXT_CHARS,
    ChunkerUnavailable,
    InProcessSemanticChunker,
)
from orchestrator.chunking.strategies import DEFAULT_STRATEGY_VERSION, resolve_strategy
from orchestrator.observability import reset_request_id, set_request_id
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.text_tokens import count_tokens
from orchestrator.types import Page
from orchestrator.url_identity import build_document_identity, evidence_id_for

CHUNK_TIMEOUT_S = 45.0


def _fake_embed(texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for text in texts:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = np.frombuffer(digest, dtype=np.uint8).astype(np.float32)[:16]
        out.append((vector / (np.linalg.norm(vector) or 1)).tolist())
    return out


def _embedding_response(texts: list[str]) -> httpx.Response:
    entries = [
        {"index": index, "embedding": vector}
        for index, vector in enumerate(_fake_embed(texts))
    ]
    return httpx.Response(200, json={"data": entries[::-1]})


class _StubTextChunker:
    def __init__(self, handler):
        self._handler = handler

    async def split_text_with_metadata(self, text: str, *, preserve_offsets: bool = False):
        return await self._handler(text, preserve_offsets)


def _page(name: str) -> Page:
    return Page(f"https://{name}.test/article", name, name)


def _exact_result(text: str, **overrides) -> list[ChunkResult]:
    values = {
        "text": text,
        "start_index": 0,
        "end_index": len(text),
        "token_count": count_tokens(text),
        "chunk_strategy": "cluster-semantic-dp",
        "embedding_degraded": False,
        "verbatim": True,
    }
    return [ChunkResult(**{**values, **overrides})]


def _service(handler, *, concurrency: int = 4, timeout_s: float = CHUNK_TIMEOUT_S):
    return InProcessSemanticChunker(
        chunker=_StubTextChunker(handler),
        concurrency=concurrency,
        timeout_s=timeout_s,
    )


def _real_service(
    transport_handler,
    *,
    concurrency: int = 4,
    timeout_s: float = CHUNK_TIMEOUT_S,
    embedding_batch_size: int = 64,
    embedding_concurrency: int = 4,
    embedding_timeout_s: float = 30.0,
    max_chunk_tokens: int | None = None,
    min_chunk_tokens: int | None = None,
    initial_segment_tokens: int | None = None,
) -> tuple[InProcessSemanticChunker, httpx.AsyncClient]:
    params = resolve_strategy(DEFAULT_STRATEGY_VERSION)
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(transport_handler))
    embedder = EmbeddingClient(
        endpoint="http://embedding:80",
        model="bge-m3",
        batch_size=embedding_batch_size,
        timeout_s=embedding_timeout_s,
        concurrency=embedding_concurrency,
        client=http_client,
    )
    chunker = ClusterSemanticChunker(
        embedder=embedder,
        max_chunk_size=max_chunk_tokens or params.max_chunk_tokens,
        min_chunk_size=min_chunk_tokens or params.min_chunk_tokens,
        initial_segment_size=initial_segment_tokens or params.initial_segment_tokens,
        length_function=params.length_function,
        separators=params.separators,
    )
    return (
        InProcessSemanticChunker(
            chunker=chunker,
            concurrency=concurrency,
            timeout_s=timeout_s,
            embedder=embedder,
        ),
        http_client,
    )


def test_exact_chunks_receive_document_evidence_identity_and_section_heading():
    document = (
        "# First\n\nAlpha evidence.\n\n"
        "```python\n# Not a section\nvalue = 1\n```\n\n"
        "## Second ###\n\nBeta evidence."
    )

    async def handler(text: str, preserve_offsets: bool):
        assert preserve_offsets is True
        code_heading = text.index("# Not a section")
        code_heading_end = text.index("\n", code_heading) + 1
        beta = text.index("Beta")
        return [
            ChunkResult(
                text=text[:code_heading],
                start_index=0,
                end_index=code_heading,
                token_count=count_tokens(text[:code_heading]),
                verbatim=True,
            ),
            ChunkResult(
                text=text[code_heading:code_heading_end],
                start_index=code_heading,
                end_index=code_heading_end,
                token_count=count_tokens(text[code_heading:code_heading_end]),
                verbatim=True,
            ),
            ChunkResult(
                text=text[beta:],
                start_index=beta,
                end_index=len(text),
                token_count=count_tokens(text[beta:]),
                verbatim=True,
            ),
        ]

    page = Page(
        "https://requested.test/start",
        "Evidence",
        document,
        source_id=4,
        final_url="https://final.test/article",
    )

    chunks = anyio.run(_service(handler).chunk, [page]).chunks

    assert len(chunks) == 3
    assert all(chunk.text == document[chunk.start_index : chunk.end_index] for chunk in chunks)
    assert all(chunk.verbatim is True for chunk in chunks)
    assert all(chunk.source_url == "https://final.test/article" for chunk in chunks)
    assert len({chunk.document_id for chunk in chunks}) == 1
    assert all(chunk.evidence_id for chunk in chunks)
    assert [chunk.section_heading for chunk in chunks] == ["First", "First", "Second"]


def test_mismatched_or_unmarked_chunks_cannot_receive_evidence_ids():
    async def handler(_text: str, _preserve_offsets: bool):
        return [
            ChunkResult(text="changed", start_index=0, end_index=5, token_count=1, verbatim=True),
            ChunkResult(text="Alpha", start_index=0, end_index=5, token_count=1, verbatim=False),
        ]

    chunks = anyio.run(
        _service(handler).chunk,
        [Page("https://a.test", "A", "Alpha evidence")],
    ).chunks

    assert len(chunks) == 2
    assert all(chunk.verbatim is False for chunk in chunks)
    assert all(chunk.start_index is None and chunk.end_index is None for chunk in chunks)
    assert all(chunk.evidence_id is None for chunk in chunks)
    assert all(chunk.section_heading is None for chunk in chunks)


@pytest.mark.parametrize(
    "text",
    [
        "Alpha beta gamma.\n\nDelta epsilon.",
        "Español naïve e\u0301lan 東京.\n\nПривет мир.",
        "# Heading\r\n\r\nFirst paragraph.\r\n\r\nSecond paragraph.",
        "![diagram](https://example.test/image.png)\n\nEvidence below the image.",
        "Repeated paragraph.\n\nRepeated paragraph.\n\nDifferent ending.",
        "雄鹰在高山峭壁上盘旋，锐利的目光俯瞰着幽深的峡谷。清晨的寒风吹过雪峰，雄鹰展翅滑翔。",
    ],
)
def test_in_process_chunker_returns_exact_source_slices_end_to_end(text):
    def transport(request: httpx.Request) -> httpx.Response:
        return _embedding_response(json.loads(request.content)["input"])

    async def exercise():
        service, http_client = _real_service(
            transport,
            initial_segment_tokens=3,
            min_chunk_tokens=1,
            max_chunk_tokens=6,
        )
        try:
            return await service.chunk([Page("https://a.test/page", "Title", text, source_id=2)])
        finally:
            await service.aclose()
            await http_client.aclose()

    outcome = anyio.run(exercise)

    assert outcome.chunks
    assert "".join(chunk.text for chunk in outcome.chunks) == text
    assert all(chunk.verbatim is True for chunk in outcome.chunks)
    assert all(chunk.text == text[chunk.start_index : chunk.end_index] for chunk in outcome.chunks)
    assert all(chunk.token_count == count_tokens(chunk.text) for chunk in outcome.chunks)
    assert all(chunk.evidence_id is not None for chunk in outcome.chunks)


def _refused(_texts):
    return httpx.Response(500)


def _connection_lost(_texts):
    raise httpx.RemoteProtocolError("connection lost")


def _not_json(_texts):
    return httpx.Response(200, text="<html></html>")


def _without_vectors(_texts):
    return httpx.Response(200, json={"error": "overloaded"})


def _one_vector_short(texts):
    return _embedding_response(texts[1:])


@pytest.mark.parametrize(
    "fail",
    [_refused, _connection_lost, _not_json, _without_vectors, _one_vector_short],
)
def test_failed_embedding_batch_degrades_only_its_page_and_preserves_exact_spans(fail):
    def text_of(prefix: str) -> str:
        return "\n\n".join(f"{prefix}{idx}a {prefix}{idx}b {prefix}{idx}c" for idx in range(10))

    broken_text = text_of("broken")
    healthy_text = text_of("healthy")

    def transport(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        if any("broken" in item for item in texts):
            return fail(texts)
        return _embedding_response(texts)

    async def exercise():
        service, http_client = _real_service(
            transport,
            initial_segment_tokens=3,
            min_chunk_tokens=1,
            max_chunk_tokens=6,
            embedding_batch_size=3,
        )
        try:
            return await service.chunk(
                [
                    Page("https://broken.test", "Broken", broken_text, source_id=1),
                    Page("https://healthy.test", "Healthy", healthy_text, source_id=2),
                ]
            )
        finally:
            await service.aclose()
            await http_client.aclose()

    outcome = anyio.run(exercise)

    broken_chunks = [c for c in outcome.chunks if c.source_url == "https://broken.test"]
    healthy_chunks = [c for c in outcome.chunks if c.source_url == "https://healthy.test"]
    assert broken_chunks and healthy_chunks
    assert all(c.embedding_degraded is True for c in broken_chunks)
    assert all(c.chunk_strategy == "cluster-semantic-greedy-token" for c in broken_chunks)
    assert "".join(c.text for c in broken_chunks) == broken_text
    assert all(c.verbatim and c.text == broken_text[c.start_index : c.end_index] for c in broken_chunks)
    assert all(c.embedding_degraded is False for c in healthy_chunks)
    assert "".join(c.text for c in healthy_chunks) == healthy_text


def test_embedding_timeout_degrades_only_timed_out_page():
    def text_of(prefix: str) -> str:
        return "\n\n".join(f"{prefix}{idx}a {prefix}{idx}b {prefix}{idx}c" for idx in range(3))

    slow_text = text_of("slow")
    healthy_text = text_of("healthy")
    later_text = text_of("later")

    async def transport(request: httpx.Request) -> httpx.Response:
        texts = json.loads(request.content)["input"]
        if any("slow1a" in item for item in texts):
            await asyncio.Event().wait()
        return _embedding_response(texts)

    async def exercise():
        service, http_client = _real_service(
            transport,
            initial_segment_tokens=3,
            min_chunk_tokens=1,
            max_chunk_tokens=6,
            embedding_batch_size=1,
            embedding_concurrency=4,
            embedding_timeout_s=2.0,
            timeout_s=45.0,
        )
        try:
            first = await service.chunk(
                [
                    Page("https://slow.test", "Slow", slow_text),
                    Page("https://healthy.test", "Healthy", healthy_text),
                ]
            )
            later = await service.chunk([Page("https://later.test", "Later", later_text)])
            return first, later
        finally:
            await service.aclose()
            await http_client.aclose()

    (outcome, later), elapsed_s = run_in_virtual_time(exercise)

    slow_chunks = [c for c in outcome.chunks if c.source_url == "https://slow.test"]
    healthy_chunks = [c for c in outcome.chunks if c.source_url == "https://healthy.test"]
    assert elapsed_s == 2.0
    assert slow_chunks and all(c.embedding_degraded is True for c in slow_chunks)
    assert all(c.chunk_strategy == "cluster-semantic-greedy-token" for c in slow_chunks)
    assert healthy_chunks and all(c.embedding_degraded is False for c in healthy_chunks)
    assert later.chunks and all(c.embedding_degraded is False for c in later.chunks)


def test_simultaneous_calls_share_embedding_concurrency_and_forward_request_ids():
    active = 0
    peak = 0
    seen_request_ids: list[str | None] = []

    async def exercise():
        nonlocal active, peak
        reached = asyncio.Event()

        async def transport(request: httpx.Request) -> httpx.Response:
            nonlocal active, peak
            seen_request_ids.append(request.headers.get("X-Request-ID"))
            active += 1
            peak = max(peak, active)
            if peak >= 2:
                reached.set()
            if not reached.is_set():
                await reached.wait()
            await asyncio.sleep(0)
            active -= 1
            return _embedding_response(json.loads(request.content)["input"])

        service, http_client = _real_service(
            transport,
            concurrency=4,
            embedding_batch_size=2,
            embedding_concurrency=2,
            initial_segment_tokens=3,
            min_chunk_tokens=1,
            max_chunk_tokens=6,
        )
        text = "\n\n".join(f"seg{idx}a seg{idx}b seg{idx}c" for idx in range(8))

        async def run_with_id(req_id: str):
            token = set_request_id(req_id)
            try:
                return await service.chunk([Page(f"https://{req_id}.test", req_id, text)])
            finally:
                reset_request_id(token)

        try:
            outcomes = await asyncio.gather(run_with_id("req-1"), run_with_id("req-2"))
            return outcomes
        finally:
            await service.aclose()
            await http_client.aclose()

    outcomes = anyio.run(exercise)

    assert peak == 2
    assert set(seen_request_ids) == {"req-1", "req-2"}
    assert all(o.chunks and not any(c.embedding_degraded for c in o.chunks) for o in outcomes)


def test_chunk_concurrency_is_bounded_and_preserves_page_order():
    active = 0
    peak = 0

    async def handler(text: str, _preserve_offsets: bool):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(1.0 if text == "a" else 0.1)
        active -= 1
        return _exact_result(text)

    service = _service(handler, concurrency=2, timeout_s=10.0)
    outcome, _elapsed_s = run_in_virtual_time(service.chunk, [_page("a"), _page("b")])

    assert peak == 2
    assert [chunk.text for chunk in outcome.chunks] == ["a", "b"]


def test_chunk_concurrency_is_shared_across_calls():
    active = 0
    peak = 0

    async def handler(text: str, _preserve_offsets: bool):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(1.0)
        active -= 1
        return _exact_result(text)

    service = _service(handler, concurrency=1, timeout_s=10.0)

    async def exercise():
        await asyncio.gather(
            service.chunk([_page("a")]),
            service.chunk([_page("b")]),
        )

    run_in_virtual_time(exercise)
    assert peak == 1


def test_deadline_keeps_the_pages_that_were_split_in_time():
    started = []
    cancelled = []

    async def handler(text: str, _preserve_offsets: bool):
        started.append(text)
        if text.startswith("stuck"):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(text)
        await asyncio.sleep(10)
        return _exact_result(text)

    service = _service(handler, concurrency=2, timeout_s=CHUNK_TIMEOUT_S)
    names = ["first", "stuck-one", "second", "stuck-two", "waiting"]

    outcome, elapsed_s = run_in_virtual_time(service.chunk, [_page(name) for name in names])

    assert [chunk.text for chunk in outcome.chunks] == ["first", "second"]
    assert outcome.pages_unchunked == 3
    assert elapsed_s == CHUNK_TIMEOUT_S
    assert started == ["first", "stuck-one", "second", "stuck-two"]
    assert sorted(cancelled) == ["stuck-one", "stuck-two"]


def test_per_page_failure_skips_only_that_page():
    async def handler(text: str, _preserve_offsets: bool):
        if text == "broken":
            raise RuntimeError("broken page")
        return _exact_result(text)

    outcome = anyio.run(
        _service(handler, concurrency=1).chunk,
        [_page("first"), _page("broken"), _page("last")],
    )

    assert [chunk.text for chunk in outcome.chunks] == ["first", "last"]
    assert outcome.pages_unchunked == 1


def test_all_pages_failing_raises_chunker_unavailable():
    async def handler(_text: str, _preserve_offsets: bool):
        raise RuntimeError("bad page")

    with pytest.raises(ChunkerUnavailable, match="all pages rejected with bad page"):
        anyio.run(_service(handler).chunk, [_page("first"), _page("last")])


def test_timeout_without_chunks_raises_timeout_reason():
    async def handler(_text: str, _preserve_offsets: bool):
        await asyncio.Event().wait()

    with pytest.raises(ChunkerUnavailable) as exc_info:
        run_in_virtual_time(_service(handler, timeout_s=5.0).chunk, [_page("slow")])

    assert exc_info.value.reason == "timeout"


def test_whitespace_only_pages_return_empty_success():
    async def handler(_text: str, _preserve_offsets: bool):
        return []

    outcome = anyio.run(_service(handler).chunk, [_page("first"), _page("last")])

    assert outcome.chunks == []
    assert outcome.pages_unchunked == 2


def test_cancelled_call_stops_open_page_tasks():
    started = []
    cancelled = []

    async def handler(text: str, _preserve_offsets: bool):
        started.append(text)
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.append(text)

    async def exercise():
        service = _service(handler, timeout_s=CHUNK_TIMEOUT_S)
        call = asyncio.create_task(service.chunk([_page("first"), _page("second")]))
        while len(started) < 2:
            await asyncio.sleep(0)
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call

    run_in_virtual_time(exercise)
    assert sorted(cancelled) == ["first", "second"]


def _send(document: str):
    seen = []

    async def handler(text: str, _preserve_offsets: bool):
        seen.append(text)
        return _exact_result(text[:5])

    outcome = anyio.run(
        _service(handler).chunk, [Page("https://long.test/article", "Long", document)]
    )
    return seen[0], outcome


@pytest.mark.parametrize(
    "document",
    [
        "short text",
        ("a" * 99 + "\n\n") * 1_980 + "b" * 20,
        "é" * MAX_CHUNK_TEXT_CHARS,
    ],
    ids=["short", "at the limit with paragraphs", "at the limit with multi-byte characters"],
)
def test_text_up_to_the_limit_is_kept_whole(document):
    sent, outcome = _send(document)

    assert len(document) <= MAX_CHUNK_TEXT_CHARS
    assert sent == document
    assert outcome.pages_shortened == 0


@pytest.mark.parametrize(
    ("kept", "rest"),
    [
        ("first\n\n" + "s" * 100_000, "\n\n" + "third part " * 10_000),
        ("a" * (MAX_CHUNK_TEXT_CHARS - 2), "\n\nb"),
        ("a" * 150_000, "\n\n" + "b" * MAX_CHUNK_TEXT_CHARS + "\n\nc"),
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

    assert len(document) > MAX_CHUNK_TEXT_CHARS
    assert document.startswith(sent)
    assert sent.rstrip() == kept
    assert outcome.pages_shortened == 1


@pytest.mark.parametrize(
    ("kept", "rest"),
    [
        ("word " * 39_999 + "word", " word"),
        ("a" * 1_000 + "\n" + "b" * 1_000, "\n" + "c" * MAX_CHUNK_TEXT_CHARS),
        ("a" * 1_000, "\t" + "b" * MAX_CHUNK_TEXT_CHARS + " c"),
    ],
    ids=[
        "white space ends at the limit",
        "single line break",
        "white space after the limit is ignored",
    ],
)
def test_longer_text_without_paragraphs_is_cut_at_the_last_white_space(kept, rest):
    document = kept + rest
    sent, outcome = _send(document)

    assert len(document) > MAX_CHUNK_TEXT_CHARS
    assert document.startswith(sent)
    assert sent.rstrip() == kept
    assert outcome.pages_shortened == 1


def test_short_introduction_does_not_replace_the_long_block_after_it():
    rows = "| cell | value |\n" * 20_000
    sent, outcome = _send("Introduction.\n\n" + rows)

    assert MAX_CHUNK_TEXT_CHARS - len("| cell | value |\n") <= len(sent) <= MAX_CHUNK_TEXT_CHARS
    assert outcome.pages_shortened == 1


@pytest.mark.parametrize("rest", ["b", " b", "\n\nb"], ids=["none", "space", "paragraph"])
def test_longer_text_without_white_space_before_the_limit_is_cut_at_the_limit(rest):
    sent, outcome = _send("a" * MAX_CHUNK_TEXT_CHARS + rest)

    assert sent == "a" * MAX_CHUNK_TEXT_CHARS
    assert outcome.pages_shortened == 1


def test_shortened_page_keeps_the_identity_and_offsets_of_its_full_text():
    document = "First paragraph.\n\n" + "word " * 20_000 + "evidence\n\n" + "tail " * 40_000
    start = document.index("evidence")
    end = start + len("evidence")

    async def handler(_text: str, _preserve_offsets: bool):
        return [
            ChunkResult(
                text="evidence",
                start_index=start,
                end_index=end,
                token_count=1,
                verbatim=True,
            )
        ]

    page = Page("https://long.test/article", "Long", document)
    outcome = anyio.run(_service(handler).chunk, [page])

    identity = build_document_identity(page.url, document)
    chunk = outcome.chunks[0]
    assert outcome.pages_shortened == 1
    assert chunk.verbatim is True
    assert (chunk.start_index, chunk.end_index) == (start, end)
    assert chunk.document_id == identity.document_id
    assert chunk.cleaned_markdown_sha256 == identity.cleaned_markdown_sha256
    assert chunk.evidence_id == evidence_id_for(
        page.url, identity.cleaned_markdown_sha256, start, end
    )
