from __future__ import annotations

import asyncio
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from inspect import isawaitable
from typing import TYPE_CHECKING, cast
from urllib.parse import urlsplit

from .crawl_policy import CrawlFrontier, CrawlPolicy, FrontierRecord
from .discovery_stage import GENERAL_GROUPS, ask_sources, source_names
from .fetch_pipeline import wire_fetch_result
from .models import (
    CrawlRequest,
    CrawlResponse,
    FetchOutcomeCount,
    FetchResult,
    MapRequest,
    MapResponse,
    SiteSourceCount,
    SiteStats,
    SiteUrlRecord,
)
from .normalize import canonical_host
from .outcome_codes import FetchOutcomeCode
from .politeness import parse_retry_after
from .resource_policy import RouteDeadlineExceeded
from .robots_policy import RobotsSnapshot, robots_body, robots_text
from .sitemap_policy import SitemapDocument, parse_sitemap
from .types import FetchIdentity, FetchOptions, FetchStageOutcome

if TYPE_CHECKING:
    from .pipeline import PipelineDeps

MAX_SITEMAP_DEPTH = 3
SITEMAP_SHARE_OF_TIME = 1 / 3
MAP_CAPABILITIES = frozenset({"markdown", "javascript", "links", "metadata", "raw_html"})
SITE_FETCH_OPTIONS = FetchOptions(identity=FetchIdentity.SITE_CRAWLER)
ROBOTS_FETCH_OPTIONS = FetchOptions(
    identity=FetchIdentity.SITE_CRAWLER,
    check_robots_txt=False,
)


@dataclass(frozen=True)
class _SitePage:
    outcome: FetchStageOutcome
    result: FetchResult | None = None


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _origin(url: str) -> str | None:
    try:
        parsed = urlsplit(url)
        host = canonical_host(parsed.hostname)
        if parsed.scheme.casefold() not in {"http", "https"} or not host:
            return None
        port = parsed.port
    except (TypeError, ValueError):
        return None
    include_port = port is not None and not (
        (parsed.scheme.casefold() == "http" and port == 80)
        or (parsed.scheme.casefold() == "https" and port == 443)
    )
    suffix = f":{port}" if include_port else ""
    return f"{parsed.scheme.casefold()}://{host}{suffix}"


def _body(outcome: FetchStageOutcome) -> str:
    if outcome.page is None:
        return ""
    return robots_body(
        outcome.page.markdown,
        outcome.page.raw_html or outcome.page.html,
        outcome.content_type or outcome.page.content_type,
    )


def _site_reason(code: FetchOutcomeCode, *, seed: bool = False) -> str:
    if seed and code == FetchOutcomeCode.UNSAFE_TARGET:
        return "unsafe_seed"
    mapping = {
        FetchOutcomeCode.UNSAFE_TARGET: "unsafe_target",
        FetchOutcomeCode.UNSAFE_REDIRECT: "unsafe_redirect",
        FetchOutcomeCode.ROBOTS_REFUSED: "robots_refused",
        FetchOutcomeCode.UPSTREAM_TIMEOUT: "upstream_timeout",
        FetchOutcomeCode.DEADLINE_CANCELLED: "deadline_cancelled",
        FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE: "malformed_upstream_response",
        FetchOutcomeCode.RATE_LIMITED: "rate_limited",
        FetchOutcomeCode.LOCAL_PROCESSING_FAILURE: "local_processing_failure",
    }
    return mapping.get(code, "upstream_failure")


class _SiteOperation:
    def __init__(
        self,
        request: MapRequest | CrawlRequest,
        deps: PipelineDeps,
        *,
        return_content: bool,
        time_limit_s: float,
    ) -> None:
        self.request = request
        self.deps = deps
        self.return_content = return_content
        self.time_limit_s = time_limit_s
        self.started = time.perf_counter()
        self.requested_origin = _origin(request.url)
        self.effective_url: str | None = None
        self.effective_origin: str | None = None
        self.frontier: CrawlFrontier | None = None
        self.results: list[FetchResult] = []
        self.page_codes: list[FetchOutcomeCode] = []
        self.warnings: list[str] = []
        self.robots: dict[str, RobotsSnapshot] = {}
        self.robots_sources: dict[str, str] = {}
        self.robots_documents_attempted = 0
        self.sitemap_candidates_examined = 0
        self.sitemap_documents_attempted = 0
        self.sitemap_documents = 0
        self.sitemap_entries = 0
        self.sitemap_truncated = 0
        self.records_out_of_scope: list[Callable[[], FrontierRecord | None]] = []
        self.page_limit_reached = False
        self.url_records_omitted = 0
        self.results_omitted = 0
        self.max_pages = min(
            request.max_pages,
            deps.resource_policy.max_internal_fanout,
        )
        if self.max_pages < request.max_pages:
            self._warning("max_pages_clamped_to_internal_fanout")

    def _warning(self, value: str) -> None:
        if value not in self.warnings and len(self.warnings) < 32:
            self.warnings.append(value)

    async def _is_safe(self, url: str) -> bool:
        try:
            result = self.deps.crawl_url_safety(url)
            if isawaitable(result):
                result = await result
            return result is True
        except Exception:
            return False

    async def _fetch_target(
        self,
        url: str,
        capabilities: frozenset[str],
        robots: RobotsSnapshot | None = None,
        *,
        options: FetchOptions = SITE_FETCH_OPTIONS,
    ) -> FetchStageOutcome:
        host = canonical_host(urlsplit(url).hostname)
        await self.deps.site_politeness.wait(
            host,
            robots_delay_s=robots.crawl_delay_s if robots else None,
        )
        try:
            outcomes = await self.deps.extractor.fetch(
                [url],
                capabilities,
                "raw_html" in capabilities,
                options,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            outcomes = []
        outcome = outcomes[0] if outcomes else FetchStageOutcome(
            requested_url=url,
            final_url=None,
            code=FetchOutcomeCode.UPSTREAM_FAILURE,
            retrieval_method="crawl4ai_browser",
            elapsed_ms=0,
        )
        retry_after = parse_retry_after(
            outcome.retry_after,
            max_delay_s=self.deps.site_max_cooldown_s,
        )
        self.deps.site_politeness.record(
            host,
            status_code=outcome.status_code,
            retry_after_s=retry_after,
        )
        if outcome.final_url and not await self._is_safe(outcome.final_url):
            return cast(
                FetchStageOutcome,
                replace(
                    outcome,
                    code=FetchOutcomeCode.UNSAFE_REDIRECT,
                    page=None,
                ),
            )
        return outcome

    async def _robots_for(self, url: str) -> RobotsSnapshot:
        origin = _origin(url)
        if origin is None:
            return RobotsSnapshot(
                "",
                self.deps.crawler_robots_user_agent,
                "unreachable",
                (),
                (),
                None,
                time.time(),
                "invalid_origin",
            )
        if origin in self.robots:
            return self.robots[origin]
        now = time.time()
        cached = self.deps.robots_cache.get(origin, now=now)
        if cached is not None:
            self.robots[origin] = cached
            self.robots_sources[origin] = "cache"
            return cached
        if self.robots_documents_attempted >= self.deps.resource_policy.max_internal_fanout:
            snapshot = RobotsSnapshot(
                origin,
                self.deps.crawler_robots_user_agent,
                "unreachable",
                (),
                (),
                None,
                now,
                "document_limit_reached",
            )
            self.robots[origin] = snapshot
            self.robots_sources[origin] = "network"
            self._warning("robots_document_limit_reached")
            return snapshot
        self.robots_documents_attempted += 1
        robots_url = f"{origin}/robots.txt"
        if not await self._is_safe(robots_url):
            snapshot = RobotsSnapshot(
                origin,
                self.deps.crawler_robots_user_agent,
                "unreachable",
                (),
                (),
                None,
                now,
                "unsafe_target",
            )
        else:
            outcome = await self._fetch_target(
                robots_url,
                MAP_CAPABILITIES,
                options=ROBOTS_FETCH_OPTIONS,
            )
            status_code = outcome.status_code
            if outcome.code == FetchOutcomeCode.CONTENT and status_code is None:
                status_code = 200
            snapshot = RobotsSnapshot.from_http(
                origin=origin,
                user_agent=self.deps.crawler_robots_user_agent,
                status_code=status_code,
                body=robots_text(outcome),
                fetched_at=now,
                max_bytes=self.deps.max_robots_bytes,
            )
        self.robots[origin] = snapshot
        self.robots_sources[origin] = "network"
        self.deps.robots_cache.put(snapshot)
        if snapshot.state != "available":
            self._warning(f"robots_{snapshot.state}:{origin}")
        return snapshot

    async def _admit(
        self,
        candidate: str,
        *,
        source: str,
        depth: int,
        modified_at: str | None = None,
        priority: float | None = None,
    ) -> FrontierRecord | None:
        try:
            scheme = urlsplit(candidate).scheme.casefold()
        except (TypeError, ValueError):
            scheme = ""
        if scheme and scheme not in {"http", "https"}:
            self.frontier.non_http_urls_skipped += 1
            return None
        normalized = self.frontier.policy.normalize(candidate)
        if normalized is None:
            return self.frontier.discover(
                candidate,
                source=source,
                depth=depth,
                safe=False,
                robots_allowed=False,
                modified_at=modified_at,
                priority=priority,
            )
        record_unchecked = partial(
            self.frontier.discover,
            normalized,
            source=source,
            depth=depth,
            safe=True,
            robots_allowed=True,
            modified_at=modified_at,
            priority=priority,
        )
        if self.frontier.policy.rejection_reason(normalized, depth) is not None:
            self.records_out_of_scope.append(record_unchecked)
            return None
        if self.frontier.is_known(normalized) or self.frontier.is_full:
            return record_unchecked()
        safe = await self._is_safe(normalized)
        robots_allowed = False
        if safe:
            robots_allowed = (await self._robots_for(normalized)).allows(normalized)
        return self.frontier.discover(
            normalized,
            source=source,
            depth=depth,
            safe=safe,
            robots_allowed=robots_allowed,
            modified_at=modified_at,
            priority=priority,
        )

    def _sitemap_origin_allowed(self, url: str) -> bool:
        try:
            seed_origin = _origin(self.effective_url)
            candidate_origin = _origin(url)
            seed_host = canonical_host(urlsplit(self.effective_url).hostname)
            candidate_host = canonical_host(urlsplit(url).hostname)
        except (TypeError, ValueError):
            return False
        return candidate_origin == seed_origin or (
            self.request.include_subdomains
            and bool(seed_host)
            and candidate_host.endswith(f".{seed_host}")
        )

    def _sitemap_roots(self, snapshot: RobotsSnapshot) -> list[str]:
        roots = list(snapshot.sitemaps)
        for path in ("/sitemap.xml", "/sitemap_index.xml"):
            candidate = f"{self.effective_origin}{path}"
            if candidate not in roots:
                roots.append(candidate)
        return roots

    def _next_sitemap_candidate(
        self,
        sitemap_url: str,
        depth: int,
        visited: set[str],
    ) -> str | None:
        normalized = self.frontier.policy.normalize(sitemap_url)
        if normalized is None or normalized in visited or depth > MAX_SITEMAP_DEPTH:
            return None
        visited.add(normalized)
        self.sitemap_candidates_examined += 1
        return normalized

    async def _fetch_sitemap_document(
        self,
        normalized: str,
    ) -> SitemapDocument | None:
        if not self._sitemap_origin_allowed(normalized):
            self._warning("sitemap_outside_scope")
            return None
        if not await self._is_safe(normalized):
            self._warning("sitemap_unsafe_target")
            return None
        robots = await self._robots_for(normalized)
        if not robots.allows(normalized):
            self._warning("sitemap_robots_refused")
            return None
        self.sitemap_documents_attempted += 1
        outcome = await self._fetch_target(normalized, MAP_CAPABILITIES, robots)
        if outcome.code != FetchOutcomeCode.CONTENT:
            self._warning(f"sitemap_{outcome.code.value}")
            return None
        sitemap_final_url = outcome.final_url or normalized
        if not self._sitemap_origin_allowed(sitemap_final_url):
            self._warning("sitemap_redirect_outside_scope")
            return None
        final_robots = await self._robots_for(sitemap_final_url)
        if not final_robots.allows(sitemap_final_url):
            self._warning("sitemap_redirect_robots_refused")
            return None
        document = parse_sitemap(
            _body(outcome),
            max_bytes=self.deps.max_sitemap_bytes,
            max_entries=self.deps.max_sitemap_entries,
        )
        if document.reason is not None:
            self._warning(f"sitemap_{document.reason}")
            return None
        return document

    async def _queue_sitemap_entries(
        self,
        document: SitemapDocument,
        depth: int,
        queue: deque[tuple[str, int]],
        visited: set[str],
    ) -> None:
        self.sitemap_documents += 1
        self.sitemap_entries += len(document.entries)
        if document.truncated:
            self.sitemap_truncated += 1
        if document.kind == "index":
            for entry in document.entries:
                if entry.url not in visited:
                    queue.append((entry.url, depth + 1))
            return
        for entry in document.entries:
            await self._admit(
                entry.url,
                source="sitemap",
                depth=0,
                modified_at=entry.modified_at,
                priority=entry.priority,
            )

    def _finish_sitemap_loading(self, queue: deque[tuple[str, int]]) -> None:
        if queue and self.sitemap_documents_attempted >= self.deps.max_sitemap_documents:
            self._warning("sitemap_document_limit_reached")
        elif queue:
            self._warning("sitemap_candidate_limit_reached")

    async def _load_sitemaps(self, snapshot: RobotsSnapshot) -> None:
        queue = deque((url, 0) for url in self._sitemap_roots(snapshot))
        visited: set[str] = set()
        clock = asyncio.get_running_loop().time
        ends_at = clock() + self.time_limit_s * SITEMAP_SHARE_OF_TIME
        while (
            queue
            and self.sitemap_documents_attempted < self.deps.max_sitemap_documents
            and self.sitemap_candidates_examined
            < self.deps.resource_policy.max_internal_fanout
        ):
            if clock() >= ends_at:
                self._warning("sitemap_time_limit_reached")
                return
            sitemap_url, depth = queue.popleft()
            normalized = self._next_sitemap_candidate(sitemap_url, depth, visited)
            if normalized is None:
                continue
            document = await self._fetch_sitemap_document(normalized)
            if document is None:
                continue
            await self._queue_sitemap_entries(document, depth, queue, visited)
        self._finish_sitemap_loading(queue)

    async def _augment_search(self) -> None:
        host = canonical_host(urlsplit(self.effective_url).hostname)
        ends_at = (
            asyncio.get_running_loop().time()
            + self.deps.resource_policy.discovery_stage_deadline_s
        )
        names = source_names(self.deps.source_schedule, *GENERAL_GROUPS)
        try:
            outcome = (
                await ask_sources(self.deps, f"site:{host}", names, None, ends_at)
            ).outcome
        except Exception:
            outcome = None
        if outcome is None:
            self._warning("search_augmentation_failed")
            return
        if outcome.unresponsive_engines:
            self._warning("search_augmentation_degraded")
        for result in outcome.results:
            await self._admit(result.url, source="search", depth=0)

    async def _record_seed_failure(self, outcome: FetchStageOutcome) -> str:
        effective = outcome.final_url or self.request.url
        self.effective_url = effective
        self.effective_origin = _origin(effective)
        self.frontier = CrawlFrontier(self._policy(effective))
        record = self.frontier.discover(
            effective,
            source="seed",
            depth=0,
            safe=True,
            robots_allowed=True,
        )
        if record is not None and record.states[-1] == "queued":
            self.frontier.pop()
            self.frontier.mark_failed(record, outcome.code.value)
        self.page_codes.append(outcome.code)
        return _site_reason(outcome.code, seed=True)

    async def _reconcile_final(
        self,
        record: FrontierRecord,
        outcome: FetchStageOutcome,
    ) -> FrontierRecord | None:
        final_url = outcome.final_url or record.url
        normalized = self.frontier.policy.normalize(final_url)
        if normalized is None or self.frontier.policy.rejection_reason(
            normalized,
            record.depth,
        ) is not None:
            return self.frontier.reconcile_final(
                record,
                final_url,
                safe=True,
                robots_allowed=True,
            )
        safe = await self._is_safe(final_url)
        robots_allowed = False
        if safe:
            robots_allowed = (await self._robots_for(final_url)).allows(final_url)
        return self.frontier.reconcile_final(
            record,
            final_url,
            safe=safe,
            robots_allowed=robots_allowed,
        )

    def _policy(self, effective_url: str) -> CrawlPolicy:
        return CrawlPolicy(
            effective_url=effective_url,
            max_depth=self.request.max_depth,
            max_discovered_urls=self.request.max_discovered_urls,
            include_parent_paths=self.request.include_parent_paths,
            include_subdomains=self.request.include_subdomains,
            include_paths=tuple(self.request.include_paths),
            exclude_paths=tuple(self.request.exclude_paths),
            query_policy=self.request.query_parameters,
            allowed_file_extensions=tuple(self.request.allowed_file_extensions),
        )

    def _seed_capabilities(self) -> frozenset[str]:
        if isinstance(self.request, CrawlRequest):
            return frozenset(self.request.capabilities) | {
                "links",
                "metadata",
                "markdown",
                "javascript",
            }
        return MAP_CAPABILITIES

    async def _fetch_page(
        self,
        url: str,
        capabilities: frozenset[str],
        robots: RobotsSnapshot | None = None,
    ) -> _SitePage:
        outcome = await self._fetch_target(url, capabilities, robots)
        if not self.return_content or outcome.code != FetchOutcomeCode.CONTENT:
            return _SitePage(outcome)
        result = wire_fetch_result(
            outcome,
            frozenset(self.request.capabilities),
            self.deps,
        )
        if result.outcome == FetchOutcomeCode.CONTENT_TOO_LARGE.value:
            return _SitePage(
                replace(outcome, code=FetchOutcomeCode.CONTENT_TOO_LARGE, page=None)
            )
        return _SitePage(outcome, result)

    def _append_content_result(self, page: _SitePage) -> None:
        if page.result is None:
            return
        self.results.append(page.result)
        self.page_codes[-1] = FetchOutcomeCode(page.result.outcome)

    async def _prepare_seed(
        self,
    ) -> tuple[
        frozenset[str] | None,
        FetchStageOutcome | None,
        RobotsSnapshot | None,
        MapResponse | CrawlResponse | None,
    ]:
        if not await self._is_safe(self.request.url):
            return None, None, None, self._response("unsafe_seed")
        seed_capabilities = self._seed_capabilities()
        seed_page = await self._fetch_page(self.request.url, seed_capabilities)
        seed = seed_page.outcome
        if seed.code != FetchOutcomeCode.CONTENT or seed.page is None:
            reason = await self._record_seed_failure(seed)
            return None, None, None, self._response(reason)
        self.effective_url = seed.final_url or self.request.url
        self.effective_origin = _origin(self.effective_url)
        if self.effective_origin is None:
            return None, None, None, self._response("unsafe_redirect")
        self.frontier = CrawlFrontier(self._policy(self.effective_url))
        robots = await self._robots_for(self.effective_url)
        seed_record = await self._admit(self.effective_url, source="seed", depth=0)
        if seed_record is None or seed_record.states[-1] == "filtered":
            reason = (
                "robots_refused"
                if seed_record and seed_record.reason == "robots_refused"
                else "no_admitted_urls"
            )
            return None, None, None, self._response(reason)
        self.frontier.pop()
        self.frontier.mark_fetched(seed_record)
        self.page_codes.append(seed.code)
        self._append_content_result(seed_page)
        return seed_capabilities, seed, robots, None

    async def _admit_page_links(
        self,
        record: FrontierRecord,
        outcome: FetchStageOutcome,
    ) -> None:
        if self.request.sitemap != "only" and record.depth < self.request.max_depth:
            for link in outcome.link_targets:
                await self._admit(
                    link,
                    source="link",
                    depth=record.depth + 1,
                )

    async def _collect_wave_redirect_fallbacks(
        self,
        wave_results: list[tuple[FrontierRecord, _SitePage]],
    ) -> dict[int, _SitePage]:
        failed_by_order: dict[int, FrontierRecord] = {
            record.order: record
            for record, page in wave_results
            if page.outcome.code != FetchOutcomeCode.CONTENT or page.outcome.page is None
        }
        if not failed_by_order:
            return {}
        fallbacks: dict[int, _SitePage] = {}
        for record, page in wave_results:
            outcome = page.outcome
            if outcome.code != FetchOutcomeCode.CONTENT or outcome.page is None:
                continue
            final_url = outcome.final_url or record.url
            target = self.frontier.existing_for_url(final_url)
            if (
                target is None
                or target is record
                or target.order not in failed_by_order
                or target.order in fallbacks
            ):
                continue
            normalized = self.frontier.policy.normalize(final_url)
            if normalized is None or self.frontier.policy.rejection_reason(
                normalized,
                record.depth,
            ) is not None:
                continue
            if not await self._is_safe(final_url):
                continue
            if not (await self._robots_for(final_url)).allows(final_url):
                continue
            fallbacks[target.order] = page
        return fallbacks

    async def _commit_page(
        self,
        record: FrontierRecord,
        page: _SitePage,
        redirect_fallbacks: dict[int, _SitePage],
    ) -> None:
        outcome = page.outcome
        self.page_codes.append(outcome.code)
        if outcome.code != FetchOutcomeCode.CONTENT or outcome.page is None:
            fallback = redirect_fallbacks.pop(record.order, None)
            if fallback is not None:
                self.frontier.mark_fetched(record)
                if fallback.result is not None:
                    self.results.append(fallback.result)
                await self._admit_page_links(record, fallback.outcome)
                return
            self.frontier.mark_failed(record, outcome.code.value)
            return
        final_record = await self._reconcile_final(record, outcome)
        if final_record is None:
            return
        self.frontier.mark_fetched(final_record)
        self._append_content_result(page)
        await self._admit_page_links(final_record, outcome)

    async def _crawl_pages(self, seed_capabilities: frozenset[str]) -> None:
        concurrency = max(1, self.deps.resource_policy.crawl_concurrency)
        per_host_limit = max(1, self.deps.resource_policy.crawl_per_host_concurrency)
        page_attempts = 1

        while page_attempts < self.max_pages:
            wave: list[tuple[FrontierRecord, RobotsSnapshot]] = []
            host_counts: Counter[str] = Counter()
            while len(wave) < concurrency and page_attempts < self.max_pages:
                blocked_hosts = {
                    host for host, count in host_counts.items() if count >= per_host_limit
                }
                record = self.frontier.pop(blocked_hosts=blocked_hosts or None)
                if record is None:
                    break
                record_robots = await self._robots_for(record.url)
                if not record_robots.allows(record.url):
                    self.frontier.mark_failed(record, "robots_refused")
                    continue
                host = canonical_host(urlsplit(record.url).hostname)
                host_counts[host] += 1
                page_attempts += 1
                wave.append((record, record_robots))

            if not wave:
                break

            tasks = [
                asyncio.create_task(
                    self._fetch_page(record.url, seed_capabilities, record_robots)
                )
                for record, record_robots in wave
            ]
            try:
                pages = await asyncio.gather(*tasks)
            finally:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                pending = [task for task in tasks if not task.done()]
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)

            wave_results = [
                (record, page) for (record, _robots), page in zip(wave, pages, strict=True)
            ]
            redirect_fallbacks = await self._collect_wave_redirect_fallbacks(wave_results)
            for record, page in wave_results:
                await self._commit_page(record, page, redirect_fallbacks)

        if page_attempts >= self.max_pages and self.frontier.cancel_queued(
            reason="page_limit_reached"
        ):
            self.page_limit_reached = True

    def _site_outcome(self) -> str:
        if self.page_limit_reached or self.frontier.omitted_due_to_limit:
            return "limit_reached"
        if any(record.states[-1] == "failed" for record in self.frontier.records) or any(
            code != FetchOutcomeCode.CONTENT for code in self.page_codes
        ):
            return "partial"
        return "completed"

    async def run(self) -> MapResponse | CrawlResponse:
        seed_capabilities, seed, robots, early_response = await self._prepare_seed()
        if early_response is not None:
            return early_response
        assert seed_capabilities is not None and seed is not None and robots is not None
        if self.request.sitemap != "skip":
            await self._load_sitemaps(robots)
        if self.request.include_search:
            await self._augment_search()
        if self.request.sitemap != "only" and self.request.max_depth > 0:
            for link in seed.link_targets:
                await self._admit(link, source="link", depth=1)
        await self._crawl_pages(seed_capabilities)
        for record in self.records_out_of_scope:
            record()
        return self._response(self._site_outcome())

    def _records(self) -> list[SiteUrlRecord]:
        if self.frontier is None:
            return []
        records = [
            SiteUrlRecord(
                url=record.url,
                depth=record.depth,
                sources=record.sources,
                states=record.states,
                reason=record.reason,
                modified_at=record.modified_at,
                priority=record.priority,
            )
            for record in self.frontier.records
        ]
        budget = self.deps.resource_policy.max_response_body_bytes // 4
        retained: list[SiteUrlRecord] = []
        used = 2
        for record in records:
            item_bytes = len(record.model_dump_json().encode("utf-8")) + 1
            if used + item_bytes > budget:
                self.url_records_omitted += 1
                continue
            retained.append(record)
            used += item_bytes
        if self.url_records_omitted:
            self._warning("url_response_budget_reached")
        return retained

    def _results(self) -> list[FetchResult]:
        budget = self.deps.resource_policy.max_response_body_bytes // 2
        retained: list[FetchResult] = []
        used = 2
        for result in self.results:
            item_bytes = len(result.model_dump_json().encode("utf-8")) + 1
            if used + item_bytes > budget:
                self.results_omitted += 1
                continue
            retained.append(result)
            used += item_bytes
        if self.results_omitted:
            self._warning("result_response_budget_reached")
        return retained

    def _stats(self) -> SiteStats:
        records = self.frontier.records if self.frontier is not None else []
        state_counts = Counter(state for record in records for state in record.states)
        source_counts = Counter(source for record in records for source in record.sources)
        fetch_counts = Counter(code.value for code in self.page_codes)
        succeeded = fetch_counts.get(FetchOutcomeCode.CONTENT.value, 0)
        robots_state = None
        robots_source = None
        if self.effective_origin and self.effective_origin in self.robots:
            robots_state = self.robots[self.effective_origin].state
            robots_source = self.robots_sources[self.effective_origin]
        return SiteStats(
            discovered=state_counts["discovered"],
            admitted=state_counts["admitted"],
            queued=state_counts["queued"],
            fetched=state_counts["fetched"],
            filtered=state_counts["filtered"],
            failed=state_counts["failed"],
            cancelled=state_counts["cancelled"],
            omitted=(self.frontier.omitted_due_to_limit if self.frontier else 0)
            + self.url_records_omitted,
            discovery_limit_omitted=(
                self.frontier.omitted_due_to_limit if self.frontier else 0
            ),
            response_budget_omitted=self.url_records_omitted,
            results_omitted=self.results_omitted,
            pages_succeeded=succeeded,
            pages_failed=len(self.page_codes) - succeeded,
            sitemap_documents_attempted=self.sitemap_documents_attempted,
            sitemap_documents=self.sitemap_documents,
            sitemap_entries=self.sitemap_entries,
            sitemap_truncated=self.sitemap_truncated,
            robots_documents_attempted=self.robots_documents_attempted,
            non_http_urls_skipped=(
                self.frontier.non_http_urls_skipped if self.frontier else 0
            ),
            robots_state=robots_state,
            robots_source=robots_source,
            source_counts=[
                SiteSourceCount(source=source, count=count)
                for source, count in sorted(source_counts.items())
            ],
            fetch_outcomes=[
                FetchOutcomeCount(outcome=outcome, count=count)
                for outcome, count in sorted(fetch_counts.items())
            ],
            elapsed_ms=_elapsed_ms(self.started),
        )

    def _response(self, outcome: str) -> MapResponse | CrawlResponse:
        records = self._records()
        results = self._results() if self.return_content else []
        values = {
            "requested_url": self.request.url,
            "effective_url": self.effective_url,
            "requested_origin": self.requested_origin,
            "effective_origin": self.effective_origin,
            "outcome": outcome,
            "urls": records,
            "stats": self._stats(),
            "warnings": self.warnings,
        }
        if self.return_content:
            return CrawlResponse(results=results, **values)
        return MapResponse(**values)


async def run_map(req: MapRequest, deps: PipelineDeps) -> MapResponse:
    time_limit_s = deps.resource_policy.map_route_deadline_s
    async with deps.admission.map_slot():
        try:
            async with asyncio.timeout(time_limit_s):
                return await _SiteOperation(
                    req, deps, return_content=False, time_limit_s=time_limit_s
                ).run()
        except TimeoutError as exc:
            raise RouteDeadlineExceeded("map") from exc


async def run_crawl(req: CrawlRequest, deps: PipelineDeps) -> CrawlResponse:
    time_limit_s = deps.resource_policy.site_crawl_route_deadline_s
    async with deps.admission.crawl_slot():
        try:
            async with asyncio.timeout(time_limit_s):
                return await _SiteOperation(
                    req, deps, return_content=True, time_limit_s=time_limit_s
                ).run()
        except TimeoutError as exc:
            raise RouteDeadlineExceeded("crawl") from exc
