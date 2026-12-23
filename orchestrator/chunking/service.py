import asyncio
from bisect import bisect_left
from dataclasses import dataclass
import math
import re
from typing import Protocol

from ..types import Chunk, ChunkOutcome, Page
from ..url_identity import build_document_identity, evidence_id_for
from .base import ChunkResult
from .embedding_client import EmbeddingClient

_HEADING = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]+(.+)(?:\r?\n|$)")
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
MAX_SECTION_HEADING_BYTES = 512
MAX_CHUNK_TEXT_CHARS = 200_000
_UP_TO_LAST_PARAGRAPH_BREAK_OF_SECOND_HALF = re.compile(
    rf".{{{MAX_CHUNK_TEXT_CHARS // 2},}}\S(?=[^\S\n]*\n[^\S\n]*\n)",
    re.DOTALL,
)
_UP_TO_LAST_WHITE_SPACE = re.compile(r".*\S(?=\s)", re.DOTALL)


class ChunkerUnavailable(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class TextChunker(Protocol):
    async def split_text_with_metadata(
        self,
        text: str,
        *,
        preserve_offsets: bool = False,
    ) -> list[ChunkResult]: ...


@dataclass(frozen=True)
class _PageChunkContext:
    final_url: str
    document_id: str
    cleaned_markdown_sha256: str
    section_headings: list[tuple[int, str]]


def _rejection_reason(failures: list[BaseException]) -> str:
    reasons = sorted({str(failure) or type(failure).__name__ for failure in failures})
    return f"all pages rejected with {', '.join(reasons)}"


def _text_within_limit(document: str) -> str:
    if len(document) <= MAX_CHUNK_TEXT_CHARS:
        return document
    beginning = document[:MAX_CHUNK_TEXT_CHARS]
    whole_part = _UP_TO_LAST_PARAGRAPH_BREAK_OF_SECOND_HALF.match(
        beginning
    ) or _UP_TO_LAST_WHITE_SPACE.match(beginning)
    return whole_part.group() if whole_part else beginning


def _exact_span(result: ChunkResult, document: str) -> tuple[int, int] | None:
    if result.verbatim is not True:
        return None
    start = result.start_index
    end = result.end_index
    if type(start) is not int or type(end) is not int or not isinstance(result.text, str):
        return None
    if start < 0 or end <= start or end > len(document):
        return None
    return (start, end) if document[start:end] == result.text else None


def _fence_state(
    line: str,
    fence: tuple[str, int] | None,
) -> tuple[tuple[str, int] | None, bool]:
    match = _FENCE.match(line)
    if fence is None:
        if match is None:
            return None, False
        marker = match.group(1)
        return (marker[0], len(marker)), True
    if match is not None:
        marker = match.group(1)
        remainder = line[match.end() :].strip()
        if marker[0] == fence[0] and len(marker) >= fence[1] and not remainder:
            return None, True
    return fence, True


def _heading(line: str) -> str | None:
    match = _HEADING.match(line)
    if match is None:
        return None
    heading = " ".join(match.group(1).rstrip(" \t#").split())
    heading = heading.encode("utf-8")[:MAX_SECTION_HEADING_BYTES].decode("utf-8", "ignore")
    return heading or None


def _section_headings(document: str) -> list[tuple[int, str]]:
    headings: list[tuple[int, str]] = []
    fence: tuple[str, int] | None = None
    offset = 0
    for line in document.splitlines(keepends=True):
        fence, inside_fence = _fence_state(line, fence)
        if not inside_fence:
            heading = _heading(line)
            if heading is not None:
                headings.append((offset, heading))
        offset += len(line)
    return headings


def _nearest_section_heading(
    headings: list[tuple[int, str]],
    start_index: int,
) -> str | None:
    index = bisect_left(headings, (start_index + 1, "")) - 1
    if index < 0:
        return None
    return headings[index][1]


class InProcessSemanticChunker:
    def __init__(
        self,
        chunker: TextChunker,
        concurrency: int,
        timeout_s: float,
        embedder: EmbeddingClient | None = None,
    ) -> None:
        if isinstance(concurrency, bool) or concurrency < 1:
            raise ValueError("concurrency must be >= 1")
        if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise ValueError("timeout_s must be a finite number > 0")
        self._chunker = chunker
        self._embedder = embedder
        self.timeout_s = timeout_s
        self._semaphore = asyncio.Semaphore(concurrency)

    async def aclose(self) -> None:
        close_chunker = getattr(self._chunker, "aclose", None)
        if close_chunker is not None:
            await close_chunker()
        if self._embedder is not None:
            await self._embedder.aclose()

    async def chunk(self, pages: list[Page]) -> ChunkOutcome:
        if not pages:
            return ChunkOutcome([])
        requests = [asyncio.create_task(self._chunk_page(page)) for page in pages]
        try:
            _answered, late = await asyncio.wait(requests, timeout=self.timeout_s)
        finally:
            for request in requests:
                request.cancel()
            answers = await asyncio.gather(*requests, return_exceptions=True)
        failures = [answer for answer in answers if isinstance(answer, BaseException)]
        chunks_by_page = [answer for answer in answers if not isinstance(answer, BaseException)]
        chunks = [chunk for page_chunks in chunks_by_page for chunk in page_chunks]
        if failures and not chunks:
            raise ChunkerUnavailable("timeout" if late else _rejection_reason(failures))
        return ChunkOutcome(
            chunks,
            pages_unchunked=len(pages) - sum(bool(page_chunks) for page_chunks in chunks_by_page),
            pages_shortened=sum(len(page.markdown) > MAX_CHUNK_TEXT_CHARS for page in pages),
        )

    async def _chunk_page(self, page: Page) -> list[Chunk]:
        final_url = page.final_url or page.url
        document_identity = build_document_identity(final_url, page.markdown)
        text = _text_within_limit(page.markdown)
        async with self._semaphore:
            results = await self._chunker.split_text_with_metadata(
                text,
                preserve_offsets=True,
            )
        context = _PageChunkContext(
            final_url=final_url,
            document_id=document_identity.document_id,
            cleaned_markdown_sha256=document_identity.cleaned_markdown_sha256,
            section_headings=_section_headings(page.markdown),
        )
        return [
            self._chunk_from_result(page, result, position, context)
            for position, result in enumerate(results)
        ]

    @staticmethod
    def _chunk_from_result(
        page: Page,
        result: object,
        position: int,
        context: _PageChunkContext,
    ) -> Chunk:
        if (
            not isinstance(result, ChunkResult)
            or not isinstance(result.text, str)
            or type(result.token_count) is not int
        ):
            raise ChunkerUnavailable("malformed_response")
        span = _exact_span(result, page.markdown)
        start_index, end_index = span if span is not None else (None, None)
        evidence_id = None
        section_heading = None
        if start_index is not None and end_index is not None:
            evidence_id = evidence_id_for(
                context.final_url,
                context.cleaned_markdown_sha256,
                start_index,
                end_index,
            )
            section_heading = _nearest_section_heading(context.section_headings, start_index)
        return Chunk(
            text=result.text,
            token_count=result.token_count,
            source_url=context.final_url,
            title=page.title,
            position=position,
            source_id=page.source_id,
            chunk_strategy=result.chunk_strategy,
            embedding_degraded=bool(result.embedding_degraded),
            start_index=start_index,
            end_index=end_index,
            verbatim=span is not None,
            document_id=context.document_id,
            evidence_id=evidence_id,
            final_url=context.final_url,
            cleaned_markdown_sha256=context.cleaned_markdown_sha256,
            section_heading=section_heading,
            evidence_metadata=page.evidence_metadata,
        )
