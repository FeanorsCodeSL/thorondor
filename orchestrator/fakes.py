"""Deterministic fakes for orchestrator tests."""
import asyncio
from collections.abc import Sequence
from typing import Any

from lxml.html import document_fromstring

from .assembly import ResultAssemblerImpl
from .clients.chunker_client import ChunkerUnavailable
from .clients.reranker_client import RerankerUnavailable
from .clients.searxng_client import DiscoveryUnavailable
from .clients.structured_extractor import DisabledStructuredExtractor
from .crawl_jobs import disabled_crawl_jobs
from .markdown_cleaner import MarkdownCleanerImpl
from .outcome_codes import FetchOutcomeCode
from .page_cache import DisabledPageCache, PageRefreshCoordinator
from .pipeline import PipelineDeps
from .politeness import HostPoliteness
from .prefilter import CandidatePrefilterImpl
from .resource_policy import ResourcePolicy, RuntimeAdmission
from .robots_policy import RobotsCache
from .selection import SelectionPolicyImpl
from .source_schedule import Reservation, Source
from .types import (
    AssembledCitation,
    AssembledPassage,
    Chunk,
    ChunkOutcome,
    DiscoveryEngineFailure,
    DiscoveryOutcome,
    DiscoveryResult,
    FetchOptions,
    FetchStageOutcome,
    Page,
    PrefilteredChunks,
    RerankerTelemetry,
    RerankOutcome,
    ScoreComponent,
    ScoredChunk,
)
from .url_identity import build_document_identity, evidence_id_for

FAKE_ARTICLE_URL = "https://a.test/article"
FAKE_RERANKER_VERSION = "fake-reranker@1"


def _fake_extract(html: str, **_kwargs: object) -> str:
    return str(document_fromstring(html).text_content())


async def _async_boundary() -> None:
    await asyncio.sleep(0)


class FakePlanner:
    def __init__(self) -> None:
        self.called = False

    async def plan(self, query: str) -> list[str]:
        await _async_boundary()
        self.called = True
        return [query]


class EmptyPlanner:
    async def plan(self, _query: str) -> list[str]:
        await _async_boundary()
        return []


class PartialPlanner:
    async def plan(self, query: str) -> list[str]:
        await _async_boundary()
        return [query, f"{query} context"][:1]


class DownPlanner:
    async def plan(self, _query: str) -> list[str]:
        await _async_boundary()
        raise RuntimeError("planner down")


class FakeSourceSchedule:
    def __init__(self) -> None:
        self.sources = (Source("fake", "open", pause_s=0),)

    async def reserve(self, names: Sequence[str], _wait_s: float) -> Reservation | None:
        await _async_boundary()
        return Reservation("fake", tuple(names)) if names else None

    async def release(
        self,
        _reservation: Reservation,
        _failures: Sequence[DiscoveryEngineFailure] | None,
    ) -> None:
        await _async_boundary()

    async def resting(self) -> dict[str, float]:
        await _async_boundary()
        return {}


class _DiscoveryThatKnowsEverySource:
    async def known_sources(
        self,
        names: Sequence[str],
        _freshness: str | None = None,
    ) -> tuple[str, ...]:
        await _async_boundary()
        return tuple(names)


class FakeDiscovery(_DiscoveryThatKnowsEverySource):
    def __init__(self) -> None:
        self.freshness_seen: list[str | None] = []

    async def search(
        self,
        _subquery: str,
        _sources: Sequence[str],
        freshness: str | None = None,
    ) -> DiscoveryOutcome:
        await _async_boundary()
        self.freshness_seen.append(freshness)
        return DiscoveryOutcome(
            [
                DiscoveryResult("A", FAKE_ARTICLE_URL, "snip", "fake", 0.9),
                DiscoveryResult("B", "https://b.test/article", "snip", "fake", 0.8),
            ],
            [],
        )


class EmptyDiscovery(_DiscoveryThatKnowsEverySource):
    async def search(
        self,
        _subquery: str,
        _sources: Sequence[str],
        _freshness: str | None = None,
    ) -> DiscoveryOutcome:
        await _async_boundary()
        return DiscoveryOutcome([], [])


class PartialDiscovery(_DiscoveryThatKnowsEverySource):
    async def search(
        self,
        _subquery: str,
        _sources: Sequence[str],
        _freshness: str | None = None,
    ) -> DiscoveryOutcome:
        await _async_boundary()
        return DiscoveryOutcome(
            [DiscoveryResult("A", FAKE_ARTICLE_URL, "snip", "fake", 0.9)],
            [],
        )


class DegradedDiscovery(_DiscoveryThatKnowsEverySource):
    async def search(
        self,
        _subquery: str,
        _sources: Sequence[str],
        _freshness: str | None = None,
    ) -> DiscoveryOutcome:
        await _async_boundary()
        return DiscoveryOutcome(
            [DiscoveryResult("A", FAKE_ARTICLE_URL, "snip", "bing", 0.9)],
            [DiscoveryEngineFailure("mojeek", "access denied")],
        )


class UnavailableDiscovery(_DiscoveryThatKnowsEverySource):
    async def search(
        self,
        _subquery: str,
        _sources: Sequence[str],
        _freshness: str | None = None,
    ) -> DiscoveryOutcome:
        await _async_boundary()
        return DiscoveryOutcome(
            [],
            [DiscoveryEngineFailure("qwant", "Suspended: access denied")],
        )


class DownDiscovery(_DiscoveryThatKnowsEverySource):
    async def search(
        self,
        _subquery: str,
        _sources: Sequence[str],
        _freshness: str | None = None,
    ) -> DiscoveryOutcome:
        await _async_boundary()
        raise DiscoveryUnavailable("down")


class FakeSelector:
    def __init__(self, subset: list[DiscoveryResult] | None = None) -> None:
        self.subset = subset

    def select(
        self,
        results: list[DiscoveryResult],
        max_urls: int,
        _blocklist: set[str],
        _allowlist: set[str] | None = None,
        _query: str | None = None,
    ) -> list[DiscoveryResult]:
        if self.subset is not None:
            return self.subset[:max_urls]
        return results[:max_urls]


class EmptySelector:
    def select(
        self,
        _results: list[DiscoveryResult],
        _max_urls: int,
        _blocklist: set[str],
        _allowlist: set[str] | None = None,
        _query: str | None = None,
    ) -> list[DiscoveryResult]:
        return []


class DownSelector:
    def select(
        self,
        _results: list[DiscoveryResult],
        _max_urls: int,
        _blocklist: set[str],
        _allowlist: set[str] | None = None,
        _query: str | None = None,
    ) -> list[DiscoveryResult]:
        raise RuntimeError("selector down")


class FakeExtractor:
    supported_capabilities = frozenset(
        {"markdown", "javascript", "links", "metadata", "raw_html", "pdf", "document"}
    )

    async def extract(self, urls: list[str]) -> list[Page]:
        await _async_boundary()
        return [Page(url, url.split("//", 1)[-1], f"Markdown for {url}") for url in urls]

    async def fetch(
        self,
        urls: list[str],
        _capabilities: frozenset[str],
        _include_raw_html: bool,
        _options: FetchOptions,
    ) -> list[FetchStageOutcome]:
        pages = await self.extract(urls)
        return [
            FetchStageOutcome(
                requested_url=page.url,
                final_url=page.url,
                code=FetchOutcomeCode.CONTENT,
                retrieval_method="fake_browser",
                elapsed_ms=0,
                status_code=200,
                content_type="text/html",
                title=page.title,
                links=page.links,
                metadata=page.metadata,
                page=page,
            )
            for page in pages
        ]


class EmptyExtractor:
    async def extract(self, _urls: list[str]) -> list[Page]:
        await _async_boundary()
        return []


class PartialExtractor:
    async def extract(self, urls: list[str]) -> list[Page]:
        await _async_boundary()
        kept = urls[: max(1, len(urls) - 1)]
        return [Page(url, url.split("//", 1)[-1], f"Markdown for {url}") for url in kept]


class DownExtractor:
    async def extract(self, _urls: list[str]) -> list[Page]:
        await _async_boundary()
        raise RuntimeError("extractor down")


def _chunk_page(page: Page, position: int) -> Chunk:
    identity = build_document_identity(page.final_url or page.url, page.markdown)
    return Chunk(
        text=page.markdown,
        token_count=len(page.markdown.split()),
        source_url=identity.final_url,
        title=page.title,
        position=position,
        source_id=page.source_id,
        start_index=0,
        end_index=len(page.markdown),
        verbatim=True,
        document_id=identity.document_id,
        evidence_id=evidence_id_for(
            identity.final_url,
            identity.cleaned_markdown_sha256,
            0,
            len(page.markdown),
        ),
        final_url=identity.final_url,
        cleaned_markdown_sha256=identity.cleaned_markdown_sha256,
        evidence_metadata=page.evidence_metadata,
    )


class FakeChunker:
    async def chunk(self, pages: list[Page]) -> ChunkOutcome:
        await _async_boundary()
        return ChunkOutcome([_chunk_page(page, 0) for page in pages])


class EmptyChunker:
    async def chunk(self, pages: list[Page]) -> ChunkOutcome:
        await _async_boundary()
        return ChunkOutcome([], pages_unchunked=len(pages))


class PartialChunker:
    async def chunk(self, pages: list[Page]) -> ChunkOutcome:
        await _async_boundary()
        kept = pages[: max(1, len(pages) - 1)]
        return ChunkOutcome(
            [_chunk_page(page, 0) for page in kept],
            pages_unchunked=len(pages) - len(kept),
        )


class DownChunker:
    async def chunk(self, _pages: list[Page]) -> ChunkOutcome:
        await _async_boundary()
        raise ChunkerUnavailable("down")


class FakeCandidatePrefilter:
    def filter(self, _query: str, chunks: list[Chunk]) -> PrefilteredChunks:
        return PrefilteredChunks(chunks, 0, len(chunks), "fake-prefilter")


class EmptyCandidatePrefilter:
    def filter(self, _query: str, chunks: list[Chunk]) -> PrefilteredChunks:
        return PrefilteredChunks([], len(chunks), 0, "fake-prefilter")


class PartialCandidatePrefilter:
    def filter(self, _query: str, chunks: list[Chunk]) -> PrefilteredChunks:
        kept = chunks[:1]
        return PrefilteredChunks(kept, len(chunks) - len(kept), len(kept), "fake-prefilter")


class DownCandidatePrefilter:
    def filter(self, _query: str, _chunks: list[Chunk]) -> PrefilteredChunks:
        raise RuntimeError("prefilter down")


class FakeReranker:
    async def rerank(self, _query: str, chunks: list[Chunk]) -> RerankOutcome:
        await _async_boundary()
        scored = [
            ScoredChunk(
                chunk,
                1.0 - (index * 0.1),
                (ScoreComponent("reranker", 1.0 - (index * 0.1), FAKE_RERANKER_VERSION),),
            )
            for index, chunk in enumerate(chunks)
        ]
        return RerankOutcome(
            scored,
            RerankerTelemetry(
                batches=1 if chunks else 0,
                scored_count=len(scored),
            ),
            FAKE_RERANKER_VERSION,
        )


class EmptyReranker:
    async def rerank(self, _query: str, _chunks: list[Chunk]) -> RerankOutcome:
        await _async_boundary()
        return RerankOutcome([], RerankerTelemetry(), FAKE_RERANKER_VERSION)


class PartialReranker:
    async def rerank(self, _query: str, chunks: list[Chunk]) -> RerankOutcome:
        await _async_boundary()
        scored = [
            ScoredChunk(
                chunk,
                1.0,
                (ScoreComponent("reranker", 1.0, FAKE_RERANKER_VERSION),),
            )
            for chunk in chunks[:1]
        ]
        return RerankOutcome(
            scored,
            RerankerTelemetry(batches=1 if chunks else 0, scored_count=len(scored)),
            FAKE_RERANKER_VERSION,
        )


class DownReranker:
    async def rerank(self, _query: str, _chunks: list[Chunk]) -> list[ScoredChunk]:
        await _async_boundary()
        raise RerankerUnavailable("down")


class FakeAssembler:
    def assemble(
        self,
        scored: list[ScoredChunk],
        token_budget: int,
        max_passages: int | None,
    ) -> tuple[list[AssembledPassage], list[AssembledCitation]]:
        passages: list[AssembledPassage] = []
        citations: list[AssembledCitation] = []
        total_tokens = 0

        for item in scored:
            if max_passages is not None and len(passages) >= max_passages:
                break
            if total_tokens + item.chunk.token_count > token_budget:
                continue
            citation_id = len(citations) + 1
            citations.append(
                AssembledCitation(
                    id=citation_id,
                    url=item.chunk.source_url,
                    title=item.chunk.title,
                    source_id=item.chunk.source_id,
                )
            )
            passages.append(
                AssembledPassage(
                    text=item.chunk.text,
                    score=item.score,
                    token_count=item.chunk.token_count,
                    citation_id=citation_id,
                    score_components=item.score_components,
                )
            )
            total_tokens += item.chunk.token_count

        return passages, citations


class EmptyAssembler:
    def assemble(
        self,
        _scored: list[ScoredChunk],
        _token_budget: int,
        _max_passages: int | None,
    ) -> tuple[list[AssembledPassage], list[AssembledCitation]]:
        return [], []


class PartialAssembler:
    def assemble(
        self,
        scored: list[ScoredChunk],
        token_budget: int,
        max_passages: int | None,
    ) -> tuple[list[AssembledPassage], list[AssembledCitation]]:
        return FakeAssembler().assemble(scored[:1], token_budget, max_passages)


class DownAssembler:
    def assemble(
        self,
        _scored: list[ScoredChunk],
        _token_budget: int,
        _max_passages: int | None,
    ) -> tuple[list[AssembledPassage], list[AssembledCitation]]:
        raise RuntimeError("assembler down")


def deps(**overrides: Any) -> PipelineDeps:
    resource_policy = overrides.pop("resource_policy", ResourcePolicy())
    values = {
        "planner": FakePlanner(),
        "discovery": FakeDiscovery(),
        "source_schedule": FakeSourceSchedule(),
        "discovery_backup": None,
        "selector": SelectionPolicyImpl(),
        "extractor": FakeExtractor(),
        "structured_extractor": DisabledStructuredExtractor(),
        "markdown_cleaner": MarkdownCleanerImpl(
            extractor=_fake_extract,
            extractor_name="fake-extractor",
            extractor_version="test",
            favor_recall=True,
            include_comments=False,
            include_tables=True,
        ),
        "chunker": FakeChunker(),
        "candidate_prefilter": CandidatePrefilterImpl(),
        "reranker": FakeReranker(),
        "assembler": ResultAssemblerImpl(),
        "default_token_budget": 4000,
        "default_max_urls": 6,
        "max_subqueries": 3,
        "profile_defaults": {
            "quick": {"token_budget": 2000, "max_urls": 5, "max_passages": 5},
            "research": {"token_budget": 8000, "max_urls": 12, "max_passages": 20},
            "deep": {"token_budget": 16000, "max_urls": 20, "max_passages": 40},
        },
        "blocklist": set(),
        "relevance_score_floor": 0.0,
        "evidence_quality_enabled": False,
        "domain_allowlist": set(),
        "allowlist_only": False,
        "url_safety": list,
        "crawl_url_safety": lambda _url: True,
        "resource_policy": resource_policy,
        "admission": RuntimeAdmission(resource_policy),
        "crawler_robots_user_agent": "ThorondorBot",
        "robots_cache": RobotsCache(86400),
        "site_politeness": HostPoliteness(
            default_delay_s=0,
            max_jitter_s=0,
            max_cooldown_s=60,
        ),
        "site_max_cooldown_s": 60,
        "max_robots_bytes": 262144,
        "max_sitemap_bytes": 262144,
        "max_sitemap_entries": 500,
        "max_sitemap_documents": 16,
        "page_cache": DisabledPageCache(),
        "page_refresh": PageRefreshCoordinator(),
        "page_cache_ttl_s": 300,
        "page_cache_stale_s": 900,
        "page_cache_retention_s": 604800,
        "page_cache_raw_html_enabled": False,
        "page_diff_max_input_lines": 2000,
        "page_diff_max_operations": 1_000_000,
        "page_diff_max_output_lines": 24,
        "crawl_jobs": disabled_crawl_jobs(),
    }
    values.update(overrides)
    return PipelineDeps(**values)
