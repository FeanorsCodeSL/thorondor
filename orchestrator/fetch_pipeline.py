from __future__ import annotations

import asyncio
import time
from collections import Counter
from inspect import isawaitable
from typing import TYPE_CHECKING

from .models import (
    FetchOutcomeCount,
    FetchRequest,
    FetchResponse,
    FetchResult,
    FetchStats,
)
from .outcome_codes import FetchOutcomeCode
from .resource_policy import RouteDeadlineExceeded
from .types import (
    REQUESTED_PAGE_SETTLE_S,
    FetchIdentity,
    FetchOptions,
    FetchStageOutcome,
    Page,
)

if TYPE_CHECKING:
    from .pipeline import PipelineDeps

RETRYABLE_FETCH_OUTCOMES = {
    FetchOutcomeCode.UPSTREAM_TIMEOUT,
    FetchOutcomeCode.DEADLINE_CANCELLED,
    FetchOutcomeCode.UPSTREAM_FAILURE,
    FetchOutcomeCode.RATE_LIMITED,
    FetchOutcomeCode.CAPACITY_UNAVAILABLE,
}


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _fetch_options(request: FetchRequest) -> FetchOptions:
    return FetchOptions(
        identity=FetchIdentity.REQUESTED_PAGE,
        settle_s=REQUESTED_PAGE_SETTLE_S,
        allow_site_api=(
            "markdown" in request.capabilities
            and "raw_html" not in request.capabilities
        ),
    )


async def _is_safe(deps: PipelineDeps, url: str) -> bool:
    try:
        result = deps.crawl_url_safety(url)
        if isawaitable(result):
            result = await result
        return result is True
    except Exception:
        return False


def _returned_bytes(
    markdown: str,
    raw_html: str | None,
    capabilities: frozenset[str],
) -> int:
    returned = (markdown if "markdown" in capabilities else None, raw_html)
    return sum(len(text.encode("utf-8", "replace")) for text in returned if text)


def _content_payload(
    page: Page | None,
    code: FetchOutcomeCode,
    capabilities: frozenset[str],
    deps: PipelineDeps,
) -> tuple[FetchOutcomeCode, str | None, str | None]:
    if code != FetchOutcomeCode.CONTENT or page is None:
        return code, None, None
    try:
        cleaned = deps.markdown_cleaner.clean(page).page
        markdown = cleaned.markdown.strip() or page.markdown.strip()
        if not markdown:
            return FetchOutcomeCode.EXTRACTION_EMPTY, None, None
        raw_html = page.raw_html or page.html if "raw_html" in capabilities else None
        if (
            _returned_bytes(markdown, raw_html, capabilities)
            > deps.resource_policy.max_content_bytes
        ):
            return FetchOutcomeCode.CONTENT_TOO_LARGE, None, None
        return code, markdown, raw_html
    except Exception:
        return FetchOutcomeCode.LOCAL_PROCESSING_FAILURE, None, None


def _response_headers(outcome: FetchStageOutcome) -> dict[str, str]:
    headers = {}
    if outcome.content_type:
        headers["content-type"] = outcome.content_type
    if outcome.etag:
        headers["etag"] = outcome.etag
    if outcome.last_modified:
        headers["last-modified"] = outcome.last_modified
    if outcome.retry_after:
        headers["retry-after"] = outcome.retry_after
    return headers


def wire_fetch_result(
    outcome: FetchStageOutcome,
    capabilities: frozenset[str],
    deps: PipelineDeps,
) -> FetchResult:
    page = outcome.page
    final_url = outcome.final_url or (page.final_url if page is not None else None)
    code, markdown, raw_html = _content_payload(
        page,
        outcome.code,
        capabilities,
        deps,
    )
    return FetchResult(
        requested_url=outcome.requested_url,
        final_url=final_url,
        outcome=code.value,
        retryable=code in RETRYABLE_FETCH_OUTCOMES,
        status_code=outcome.status_code,
        content_type=outcome.content_type,
        title=outcome.title,
        retrieval_method=outcome.retrieval_method or None,
        elapsed_ms=outcome.elapsed_ms,
        capabilities=sorted(capabilities),
        markdown=markdown if "markdown" in capabilities else None,
        raw_html=raw_html,
        links=outcome.links if "links" in capabilities else {},
        metadata=outcome.metadata if "metadata" in capabilities else {},
        response_headers=_response_headers(outcome),
    )


async def _fetch_live_urls(
    request: FetchRequest,
    safe_urls: list[str],
    capabilities: frozenset[str],
    deps: PipelineDeps,
) -> list[FetchResult]:
    if not safe_urls:
        return []
    fetched = await deps.extractor.fetch(
        safe_urls,
        capabilities,
        "raw_html" in capabilities,
        _fetch_options(request),
    )
    by_url = {item.requested_url: item for item in fetched}
    results: list[FetchResult] = []
    for url in safe_urls:
        outcome = by_url.get(
            url,
            FetchStageOutcome(
                requested_url=url,
                final_url=None,
                code=FetchOutcomeCode.UPSTREAM_FAILURE,
                retrieval_method="crawl4ai_browser",
                elapsed_ms=0,
            ),
        )
        results.append(wire_fetch_result(outcome, capabilities, deps))
    return results


async def _run_fetch(req: FetchRequest, deps: PipelineDeps) -> FetchResponse:
    started = time.perf_counter()
    capabilities = frozenset(req.capabilities)
    supported = frozenset(getattr(deps.extractor, "supported_capabilities", ()))
    unsupported = capabilities - supported
    results: list[FetchResult] = []
    safe_urls: list[str] = []
    if unsupported:
        results = [
            wire_fetch_result(
                FetchStageOutcome(
                    requested_url=url,
                    final_url=None,
                    code=FetchOutcomeCode.UNSUPPORTED_CAPABILITY,
                    retrieval_method="",
                    elapsed_ms=0,
                ),
                capabilities,
                deps,
            )
            for url in req.urls
        ]
    else:
        for url in req.urls:
            if await _is_safe(deps, url):
                safe_urls.append(url)
            else:
                results.append(
                    wire_fetch_result(
                        FetchStageOutcome(
                            requested_url=url,
                            final_url=None,
                            code=FetchOutcomeCode.UNSAFE_TARGET,
                            retrieval_method="",
                            elapsed_ms=0,
                        ),
                        capabilities,
                        deps,
                    )
                )
        results.extend(await _fetch_live_urls(req, safe_urls, capabilities, deps))
    order = {url: index for index, url in enumerate(req.urls)}
    results.sort(key=lambda item: order[item.requested_url])
    counts = Counter(item.outcome for item in results)
    succeeded = counts.get(FetchOutcomeCode.CONTENT.value, 0)
    return FetchResponse(
        results=results,
        stats=FetchStats(
            requested=len(req.urls),
            succeeded=succeeded,
            failed=len(req.urls) - succeeded,
            outcomes=[
                FetchOutcomeCount(outcome=outcome, count=count)
                for outcome, count in sorted(counts.items())
            ],
            elapsed_ms=_elapsed_ms(started),
        ),
    )


async def run_fetch(req: FetchRequest, deps: PipelineDeps) -> FetchResponse:
    async with deps.admission.fetch_slot():
        try:
            async with asyncio.timeout(deps.resource_policy.fetch_route_deadline_s):
                return await _run_fetch(req, deps)
        except TimeoutError as exc:
            raise RouteDeadlineExceeded("fetch") from exc
