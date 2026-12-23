"""Protocols for orchestrator pipeline stages."""
from collections.abc import Sequence
from typing import Protocol

from .clients.structured_extractor import StructuredModelResult
from .page_cache import CacheRepositoryStats, PageCacheRecord, StoredTargetSnapshot
from .source_schedule import Reservation, Source
from .types import (
    AssembledCitation,
    AssembledPassage,
    Chunk,
    ChunkOutcome,
    CleanedPage,
    DiscoveryEngineFailure,
    DiscoveryOutcome,
    DiscoveryResult,
    FetchOptions,
    FetchStageOutcome,
    Page,
    PrefilteredChunks,
    RerankOutcome,
    ScoredChunk,
)


class QueryPlanner(Protocol):
    async def plan(self, query: str) -> list[str]: ...


class SearchDiscovery(Protocol):
    async def known_sources(
        self,
        names: Sequence[str],
        freshness: str | None = None,
    ) -> Sequence[str]: ...

    async def search(
        self,
        subquery: str,
        sources: Sequence[str],
        freshness: str | None = None,
    ) -> DiscoveryOutcome: ...


class DiscoverySchedule(Protocol):
    sources: tuple[Source, ...]

    async def reserve(self, names: Sequence[str], wait_s: float) -> Reservation | None: ...

    async def release(
        self,
        reservation: Reservation,
        failures: Sequence[DiscoveryEngineFailure] | None,
    ) -> None: ...

    async def resting(self) -> dict[str, float]: ...


class DiscoveryBackup(Protocol):
    source: str

    async def search(self, query: str, freshness: str | None = None) -> DiscoveryOutcome: ...


class SelectionPolicy(Protocol):
    def select(
        self,
        results: list[DiscoveryResult],
        max_urls: int,
        blocklist: set[str],
        allowlist: set[str] | None = None,
        query: str | None = None,
    ) -> list[DiscoveryResult]: ...


class ContentExtractor(Protocol):
    async def extract(self, urls: list[str]) -> list[Page]: ...

    async def fetch(
        self,
        urls: list[str],
        capabilities: frozenset[str],
        include_raw_html: bool,
        options: FetchOptions,
    ) -> list[FetchStageOutcome]: ...


class StructuredDataExtractor(Protocol):
    async def extract(
        self,
        markdown: str,
        schema: dict[str, object],
    ) -> StructuredModelResult: ...


class PageCacheRepository(Protocol):
    enabled: bool

    async def get(self, cache_key: str) -> PageCacheRecord | None: ...

    async def put(self, record: PageCacheRecord) -> None: ...

    async def put_with_target(
        self,
        record: PageCacheRecord,
        locator_hash: str,
        snapshot: StoredTargetSnapshot,
    ) -> None: ...

    async def get_target(
        self, cache_key: str, locator_hash: str
    ) -> StoredTargetSnapshot | None: ...

    async def put_target(
        self,
        cache_key: str,
        locator_hash: str,
        snapshot: StoredTargetSnapshot,
    ) -> None: ...

    async def delete(self, cache_key: str) -> None: ...

    async def clear_url(self, url_identity: str) -> int: ...

    async def cleanup(self, now: float | None = None) -> int: ...

    async def stats(self) -> CacheRepositoryStats: ...

    async def aclose(self) -> None: ...

    async def start(self) -> None: ...


class MarkdownCleaner(Protocol):
    def clean(self, page: Page) -> CleanedPage: ...


class SemanticChunker(Protocol):
    async def chunk(self, pages: list[Page]) -> ChunkOutcome: ...


class CandidatePrefilter(Protocol):
    def filter(self, query: str, chunks: list[Chunk]) -> PrefilteredChunks: ...


class Reranker(Protocol):
    async def rerank(self, query: str, chunks: list[Chunk]) -> RerankOutcome: ...


class ResultAssembler(Protocol):
    def assemble(
        self,
        scored: list[ScoredChunk],
        token_budget: int,
        max_passages: int | None,
    ) -> tuple[list[AssembledPassage], list[AssembledCitation]]: ...
