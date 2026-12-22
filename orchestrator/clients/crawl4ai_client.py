"""Crawl4AI extraction client."""
import asyncio
import json
import logging
import math
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from html import unescape
from inspect import isawaitable
from urllib.parse import urlparse
from weakref import WeakValueDictionary

import httpx

from ..observability import redact_url, request_id_headers
from ..outcome_codes import FetchOutcomeCode
from ..site_addresses import SiteAddress, read_site_answer, site_address_for
from ..types import FetchIdentity, FetchOptions, FetchStageOutcome, JsonValue, Page
from thorondor_contracts import FETCH_CAPABILITIES

logger = logging.getLogger(__name__)

DEFAULT_PAGE_TIMEOUT_S = 15
DEFAULT_MAX_CRAWL_RESPONSE_BYTES = 40_000_000
MIN_TIME_TO_SEND_S = 2
TIME_TO_RETURN_S = 1
PAGES_PER_BROWSER_SESSION = 25
MAX_TITLE_BYTES = 1024
MAX_FINAL_URL_BYTES = 8192
MAX_RESPONSE_HEADER_BYTES = 1024
MAX_METADATA_ITEMS = 32
MAX_METADATA_BYTES = 4096
MAX_LINK_ITEMS = 64
MAX_LINK_BYTES = 8192
MAX_JSON_DEPTH = 8
CHALLENGE_MARKERS = (
    "captcha",
    "cf-chl",
    "challenge-platform",
    "checking your connection before continuing",
    "please verify your browser",
    "verify you are human",
    "just a moment",
)
CHALLENGE_STATUSES = frozenset({403, 503})
SHORT_PAGE_CHARS = 500
ROBOTS_REFUSAL = "Access denied by robots.txt"
BLOCK_NOTICE = "Blocked by anti-bot protection"
LITTLE_TEXT_REASONS = ("Structural:", "Near-empty content")
SERVER_ERROR_REASON = "HTTP 5"
HTML_MEDIA_TYPES = frozenset({"text/html", "application/xhtml+xml"})
TEXT_MEDIA_TYPES = HTML_MEDIA_TYPES | {
    "application/xml",
    "application/rss+xml",
    "application/json",
}
_SCRIPT_STYLE = re.compile(
    r"<(script|style|noscript)\b[^>]*>(?:.*?</\1>|.*)",
    re.IGNORECASE | re.DOTALL,
)
_HTML_TAG = re.compile(r"<[^>]+>")
_PREFORMATTED = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.IGNORECASE | re.DOTALL)


def _json_size(value: object) -> int | None:
    try:
        return len(
            json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(
                "utf-8"
            )
        )
    except (TypeError, ValueError):
        return None


def _is_json_scalar(value: object) -> bool:
    if value is None or isinstance(value, (str, bool, int)):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _fits_json_budget(value: object, max_bytes: int) -> bool:
    size = _json_size(value)
    return size is not None and size <= max_bytes


def _bounded_utf8(value: str, max_bytes: int) -> str:
    return value.encode("utf-8", "replace")[:max_bytes].decode("utf-8", "ignore")


def _is_utf8_within_limit(value: str | None, max_bytes: int) -> bool:
    if value is None:
        return False
    try:
        return len(value.encode("utf-8")) <= max_bytes
    except UnicodeError:
        return False


def _append_json_mapping(
    source: dict[object, object],
    target: dict[str, JsonValue],
    root: dict[str, JsonValue],
    remaining_items: list[int],
    max_bytes: int,
    depth: int,
) -> None:
    entries = sorted(
        ((key, value) for key, value in source.items() if isinstance(key, str)),
        key=lambda entry: entry[0],
    )
    for key, value in entries:
        if remaining_items[0] == 0:
            return
        outcome = _append_json_value(target, key, value, root, remaining_items, max_bytes, depth)
        if outcome == "truncated":
            return


def _append_json_list(
    source: list[object],
    target: list[JsonValue],
    root: dict[str, JsonValue],
    remaining_items: list[int],
    max_bytes: int,
    depth: int,
) -> None:
    for value in source:
        if remaining_items[0] == 0:
            return
        outcome = _append_json_value(target, None, value, root, remaining_items, max_bytes, depth)
        if outcome == "truncated":
            return


def _append_json_value(
    target: dict[str, JsonValue] | list[JsonValue],
    key: str | None,
    value: object,
    root: dict[str, JsonValue],
    remaining_items: list[int],
    max_bytes: int,
    depth: int,
) -> str:
    if _is_json_scalar(value):
        candidate: JsonValue = value
    elif depth >= MAX_JSON_DEPTH:
        return "invalid"
    elif isinstance(value, dict):
        candidate = {}
    elif isinstance(value, list):
        candidate = []
    else:
        return "invalid"

    if isinstance(target, dict):
        if key is None:
            return "invalid"
        target[key] = candidate
    else:
        target.append(candidate)

    if not _fits_json_budget(root, max_bytes):
        if isinstance(target, dict):
            del target[key]
        else:
            target.pop()
        return "truncated"

    remaining_items[0] -= 1
    if isinstance(value, dict):
        _append_json_mapping(value, candidate, root, remaining_items, max_bytes, depth + 1)
    elif isinstance(value, list):
        _append_json_list(value, candidate, root, remaining_items, max_bytes, depth + 1)
    return "included"


def _bounded_json_mapping(value: object, max_items: int, max_bytes: int) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        return {}
    result: dict[str, JsonValue] = {}
    _append_json_mapping(value, result, result, [max_items], max_bytes, 0)
    return result


def _media_type(content_type: str | None) -> str:
    return (content_type or "").split(";", 1)[0].strip().casefold()


def _is_text(media_type: str) -> bool:
    return media_type.startswith("text/") or media_type in TEXT_MEDIA_TYPES


def _visible_text(html: str) -> str:
    without_scripts = _SCRIPT_STYLE.sub(" ", html)
    return " ".join(unescape(_HTML_TAG.sub(" ", without_scripts)).split())


@dataclass
class _PageRequest:
    url: str
    deadline: float
    options: FetchOptions
    sent: bool = False


class Crawl4aiExtractor:
    supported_capabilities = frozenset(FETCH_CAPABILITIES)

    def __init__(
        self,
        base_url: str,
        concurrency: int,
        timeout_s: float,
        respect_robots_txt: bool,
        per_host_concurrency: int,
        crawler_user_agent: str,
        url_safety: Callable[[str], bool | Awaitable[bool]],
        client: httpx.AsyncClient | None = None,
        api_key: str | None = None,
        page_timeout_s: float = DEFAULT_PAGE_TIMEOUT_S,
        max_crawl_response_bytes: int = DEFAULT_MAX_CRAWL_RESPONSE_BYTES,
    ) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be >= 1")
        if timeout_s <= 0:
            raise ValueError("timeout_s must be > 0")
        if per_host_concurrency < 1:
            raise ValueError("per_host_concurrency must be >= 1")
        if not crawler_user_agent:
            raise ValueError("crawler_user_agent must not be blank")
        if page_timeout_s <= 0:
            raise ValueError("page_timeout_s must be > 0")
        if max_crawl_response_bytes < 1:
            raise ValueError("max_crawl_response_bytes must be >= 1")
        self.base_url = base_url.rstrip("/")
        self.concurrency = concurrency
        self.timeout_s = timeout_s
        self.respect_robots_txt = respect_robots_txt
        self.per_host_concurrency = per_host_concurrency
        self.api_key = api_key
        self.crawler_user_agent = crawler_user_agent
        self.url_safety = url_safety
        self.page_timeout_s = page_timeout_s
        self.max_crawl_response_bytes = max_crawl_response_bytes
        self._global_semaphore = asyncio.Semaphore(concurrency)
        self._host_semaphores: WeakValueDictionary[str, asyncio.Semaphore] = (
            WeakValueDictionary()
        )
        timeout = httpx.Timeout(
            self.timeout_s,
            connect=min(5.0, self.timeout_s),
            read=self.timeout_s,
            write=self.timeout_s,
            pool=self.timeout_s,
        )
        self._client = client or httpx.AsyncClient(
            timeout=timeout,
            limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency),
        )
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def extract(self, urls: list[str]) -> list[Page]:
        outcomes = await self.fetch(
            urls,
            self.supported_capabilities,
            False,
            FetchOptions(identity=FetchIdentity.REQUESTED_PAGE),
        )
        return [
            outcome.page
            for outcome in outcomes
            if outcome.code == FetchOutcomeCode.CONTENT and outcome.page is not None
        ]

    def _crawl_payload(self, url: str, options: FetchOptions, page_timeout_s: float) -> dict[str, object]:
        is_site_crawler = options.identity == FetchIdentity.SITE_CRAWLER
        browser_params: dict[str, object] = {"max_pages_before_recycle": PAGES_PER_BROWSER_SESSION}
        if is_site_crawler:
            browser_params["user_agent"] = self.crawler_user_agent
        crawler_params = {
            "stream": False,
            "cache_mode": "bypass",
            "check_robots_txt": is_site_crawler and self.respect_robots_txt,
            "page_timeout": int(page_timeout_s * 1000),
        }
        if options.settle_s is not None:
            crawler_params["delay_before_return_html"] = options.settle_s
        return {
            "urls": [url],
            "browser_config": {
                "type": "BrowserConfig",
                "params": browser_params,
            },
            "crawler_config": {
                "type": "CrawlerRunConfig",
                "params": crawler_params,
            },
        }

    async def fetch(
        self,
        urls: list[str],
        capabilities: frozenset[str],
        include_raw_html: bool,
        options: FetchOptions,
    ) -> list[FetchStageOutcome]:
        if not urls:
            return []
        requested_capabilities = frozenset(capabilities)
        if include_raw_html:
            requested_capabilities |= {"raw_html"}
        deadline = asyncio.get_running_loop().time() + self.timeout_s
        tasks = [
            (
                request,
                asyncio.create_task(
                    self._guarded_fetch_one_outcome(request, requested_capabilities)
                ),
            )
            for request in (_PageRequest(url, deadline, options) for url in urls)
        ]
        try:
            done, pending = await asyncio.wait(
                [task for _request, task in tasks],
                timeout=self.timeout_s,
            )
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            return [
                task.result()
                if task in done
                else FetchStageOutcome(
                    requested_url=request.url,
                    final_url=None,
                    code=(
                        FetchOutcomeCode.UPSTREAM_TIMEOUT
                        if request.sent
                        else FetchOutcomeCode.CAPACITY_UNAVAILABLE
                    ),
                    retrieval_method="crawl4ai_browser",
                    elapsed_ms=int(self.timeout_s * 1000),
                )
                for request, task in tasks
            ]
        except BaseException:
            for _request, task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(
                *(task for _request, task in tasks),
                return_exceptions=True,
            )
            raise

    async def _guarded_fetch_one_outcome(
        self,
        request: _PageRequest,
        capabilities: frozenset[str],
    ) -> FetchStageOutcome:
        started = time.perf_counter()
        try:
            return await self._fetch_one_outcome(request, capabilities, started)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Crawl failed during local processing for %s", redact_url(request.url))
            return self._failure_outcome(
                request.url,
                FetchOutcomeCode.LOCAL_PROCESSING_FAILURE,
                started,
            )

    def _host_semaphore(self, url: str) -> asyncio.Semaphore:
        host = urlparse(url).hostname or ""
        semaphore = self._host_semaphores.get(host)
        if semaphore is None:
            semaphore = asyncio.Semaphore(self.per_host_concurrency)
            self._host_semaphores[host] = semaphore
        return semaphore

    async def _fetch_one_outcome(
        self,
        request: _PageRequest,
        capabilities: frozenset[str],
        started: float,
    ) -> FetchStageOutcome:
        async with self._host_semaphore(request.url), self._global_semaphore:
            site_outcome = await self._site_api_outcome(request, capabilities, started)
            if site_outcome is not None:
                return site_outcome
            time_to_load_s = self._time_to_load_s(request)
            if time_to_load_s < MIN_TIME_TO_SEND_S:
                return self._failure_outcome(
                    request.url,
                    FetchOutcomeCode.CAPACITY_UNAVAILABLE,
                    started,
                )
            request.sent = True
            return await self._crawl(
                request.url,
                capabilities,
                request.options,
                min(self.page_timeout_s, time_to_load_s - TIME_TO_RETURN_S),
                started,
            )

    @staticmethod
    def _time_to_load_s(request: _PageRequest) -> float:
        return (
            request.deadline
            - asyncio.get_running_loop().time()
            - (request.options.settle_s or 0)
        )

    async def _site_api_outcome(
        self,
        request: _PageRequest,
        capabilities: frozenset[str],
        started: float,
    ) -> FetchStageOutcome | None:
        options = request.options
        if not options.allow_site_api or options.identity != FetchIdentity.REQUESTED_PAGE:
            return None
        step: SiteAddress | Page | None = site_address_for(request.url)
        if step is None:
            return None
        time_to_load_s = self._time_to_load_s(request)
        deadline = asyncio.get_running_loop().time() + min(
            time_to_load_s / 2,
            time_to_load_s - MIN_TIME_TO_SEND_S - TIME_TO_RETURN_S,
        )
        api_request = _PageRequest(request.url, deadline, request.options)
        try:
            async with asyncio.timeout_at(deadline):
                while isinstance(step, SiteAddress):
                    step = await self._read_site_address(step, api_request, capabilities, started)
        except TimeoutError:
            return None
        if step is None:
            return None
        page = replace(step, title=_bounded_utf8(step.title, MAX_TITLE_BYTES))
        return FetchStageOutcome(
            requested_url=request.url,
            final_url=page.final_url,
            code=FetchOutcomeCode.CONTENT,
            retrieval_method="site_api",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
            title=page.title,
            page=page,
        )

    async def _read_site_address(
        self,
        address: SiteAddress,
        request: _PageRequest,
        capabilities: frozenset[str],
        started: float,
    ) -> SiteAddress | Page | None:
        if not await self._is_safe(address.url):
            return None
        time_to_load_s = self._time_to_load_s(request)
        if time_to_load_s < MIN_TIME_TO_SEND_S:
            return None
        outcome = await self._crawl(
            address.url,
            capabilities,
            request.options,
            min(self.page_timeout_s, time_to_load_s - TIME_TO_RETURN_S),
            started,
        )
        return read_site_answer(address, self._json_answer(outcome.page))

    async def _crawl(
        self,
        source_url: str,
        capabilities: frozenset[str],
        options: FetchOptions,
        page_timeout_s: float,
        started: float,
    ) -> FetchStageOutcome:
        headers = (
            {"Authorization": f"Bearer {self.api_key}"}
            if self.api_key
            else None
        )
        try:
            request = self._client.build_request(
                "POST",
                f"{self.base_url}/crawl",
                json=self._crawl_payload(source_url, options, page_timeout_s),
                headers=request_id_headers(headers),
            )
            response = await self._client.send(request, stream=True)
            try:
                if response.status_code == 429:
                    return self._failure_outcome(
                        source_url,
                        FetchOutcomeCode.RATE_LIMITED,
                        started,
                        status_code=429,
                    )
                if response.status_code != 200:
                    return self._failure_outcome(
                        source_url,
                        FetchOutcomeCode.UPSTREAM_FAILURE,
                        started,
                        status_code=response.status_code,
                    )
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > self.max_crawl_response_bytes:
                        return self._failure_outcome(
                            source_url,
                            FetchOutcomeCode.CONTENT_TOO_LARGE,
                            started,
                            status_code=response.status_code,
                        )
                    body.extend(chunk)
                try:
                    payload = json.loads(bytes(body))
                except ValueError:
                    return self._failure_outcome(
                        source_url,
                        FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE,
                        started,
                    )
            finally:
                await response.aclose()
        except httpx.TimeoutException:
            return self._failure_outcome(
                source_url,
                FetchOutcomeCode.UPSTREAM_TIMEOUT,
                started,
            )
        except httpx.HTTPError:
            return self._failure_outcome(
                source_url,
                FetchOutcomeCode.UPSTREAM_FAILURE,
                started,
            )
        return await self._outcome_from_payload(
            source_url,
            payload,
            capabilities,
            started,
        )

    @staticmethod
    def _failure_outcome(
        source_url: str,
        code: FetchOutcomeCode,
        started: float,
        status_code: int | None = None,
    ) -> FetchStageOutcome:
        return FetchStageOutcome(
            requested_url=source_url,
            final_url=None,
            code=code,
            retrieval_method="crawl4ai_browser",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
            status_code=status_code,
        )

    @staticmethod
    def _strict_result_items(payload: object) -> list[dict[str, JsonValue]] | None:
        if not isinstance(payload, dict):
            return None
        if "results" in payload:
            results = payload["results"]
            if not isinstance(results, list) or not results:
                return None
            return results if all(isinstance(item, dict) for item in results) else None
        recognized = {
            "success",
            "url",
            "redirected_url",
            "markdown",
            "content",
            "fit_markdown",
            "raw_markdown",
            "html",
            "cleaned_html",
            "fit_html",
        }
        return [payload] if recognized & payload.keys() else None

    @staticmethod
    def _shows_challenge(status_code: int | None, markdown: str, html: str | None) -> bool:
        sample = f"{markdown}\n{html or ''}"[:16384].casefold()
        if not any(marker in sample for marker in CHALLENGE_MARKERS):
            return False
        if status_code in CHALLENGE_STATUSES:
            return True
        return len(_visible_text(html or markdown)) < SHORT_PAGE_CHARS

    @staticmethod
    def _is_empty_shell(html: str | None) -> bool:
        if not html or "<script" not in html.casefold():
            return False
        return len(_visible_text(html)) < 32

    @staticmethod
    def _error_message(item: dict[str, JsonValue]) -> str:
        value = item.get("error_message")
        return value if isinstance(value, str) else ""

    @staticmethod
    def _block_reason(error_message: str) -> str | None:
        _before, notice, reason = error_message.partition(BLOCK_NOTICE)
        return reason.lstrip(": ") if notice else None

    @staticmethod
    def _is_text_file(status_code: int | None, content_type: str | None) -> bool:
        media_type = _media_type(content_type)
        return (
            status_code is not None
            and 200 <= status_code <= 299
            and _is_text(media_type)
            and media_type not in HTML_MEDIA_TYPES
        )

    @staticmethod
    def _json_answer(page: Page | None) -> object:
        if page is None or not Crawl4aiExtractor._is_text_file(page.status_code, page.content_type):
            return None
        shown = _PREFORMATTED.search(page.raw_html or "")
        try:
            return json.loads(unescape(shown[1])) if shown else None
        except (ValueError, RecursionError):
            return None

    @staticmethod
    def _unsupported_content_code(
        content_type: str | None,
        capabilities: frozenset[str],
    ) -> FetchOutcomeCode | None:
        if not content_type:
            return None
        media_type = _media_type(content_type)
        if media_type == "application/pdf":
            return None if "pdf" in capabilities else FetchOutcomeCode.UNSUPPORTED_CAPABILITY
        document_types = {
            "application/msword",
            "application/rtf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.oasis.opendocument.text",
        }
        if media_type in document_types:
            return None if "document" in capabilities else FetchOutcomeCode.UNSUPPORTED_CAPABILITY
        if _is_text(media_type):
            return None
        return FetchOutcomeCode.UNSUPPORTED_CONTENT

    async def _terminal_outcome_code(
        self,
        source_url: str,
        final_url: str,
        status_code: int | None,
        item: dict[str, JsonValue],
        markdown: str,
        html: str | None,
        content_type: str | None,
        capabilities: frozenset[str],
    ) -> FetchOutcomeCode | None:
        if await self._has_unsafe_final_url(source_url, final_url):
            return FetchOutcomeCode.UNSAFE_REDIRECT
        if status_code == 429:
            return FetchOutcomeCode.RATE_LIMITED
        error_message = self._error_message(item)
        if ROBOTS_REFUSAL in error_message:
            return FetchOutcomeCode.ROBOTS_REFUSED
        block_reason = self._block_reason(error_message)
        if block_reason is not None and not block_reason.startswith(
            (*LITTLE_TEXT_REASONS, SERVER_ERROR_REASON)
        ):
            return FetchOutcomeCode.CHALLENGE
        text_file = self._is_text_file(status_code, content_type)
        if not text_file and self._shows_challenge(status_code, markdown, html):
            return FetchOutcomeCode.CHALLENGE
        only_little_text = block_reason is not None and block_reason.startswith(LITTLE_TEXT_REASONS)
        if item.get("success") is False and not (text_file and only_little_text):
            if "Timeout" in error_message and "ms exceeded" in error_message:
                return FetchOutcomeCode.UPSTREAM_TIMEOUT
            return FetchOutcomeCode.UPSTREAM_FAILURE
        return self._unsupported_content_code(content_type, capabilities)

    async def _outcome_from_payload(
        self,
        source_url: str,
        payload: object,
        capabilities: frozenset[str],
        started: float,
    ) -> FetchStageOutcome:
        items = self._strict_result_items(payload)
        if items is None:
            return self._failure_outcome(
                source_url,
                FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE,
                started,
            )
        item = items[0]
        final_url = self._final_url(source_url, item)
        if not _is_utf8_within_limit(final_url, MAX_FINAL_URL_BYTES):
            return self._failure_outcome(
                source_url,
                FetchOutcomeCode.MALFORMED_UPSTREAM_RESPONSE,
                started,
            )
        status_code = self._status_code(item)
        raw_metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        metadata = _bounded_json_mapping(raw_metadata, MAX_METADATA_ITEMS, MAX_METADATA_BYTES)
        links = _bounded_json_mapping(item.get("links"), MAX_LINK_ITEMS, MAX_LINK_BYTES)
        title = self._title_from_result(item, raw_metadata, source_url)
        (
            content_type,
            etag,
            last_modified,
            retry_after,
        ) = self._allowlisted_response_headers(item)
        markdown = self._markdown_from_result(item, payload if isinstance(payload, dict) else {})
        html = self._html_from_result(item, payload if isinstance(payload, dict) else {})
        raw_html = self._raw_html_from_result(item, payload if isinstance(payload, dict) else {})
        base = {
            "requested_url": source_url,
            "final_url": final_url,
            "retrieval_method": "crawl4ai_browser",
            "elapsed_ms": int((time.perf_counter() - started) * 1000),
            "status_code": status_code,
            "content_type": content_type,
            "title": title,
            "links": links,
            "metadata": metadata,
            "etag": etag,
            "last_modified": last_modified,
            "retry_after": retry_after,
        }
        terminal_code = await self._terminal_outcome_code(
            source_url,
            final_url,
            status_code,
            item,
            markdown,
            html,
            content_type,
            capabilities,
        )
        if terminal_code is not None:
            return FetchStageOutcome(code=terminal_code, **base)
        if not markdown:
            code = (
                FetchOutcomeCode.EMPTY_SHELL
                if self._is_empty_shell(html)
                else FetchOutcomeCode.EXTRACTION_EMPTY
            )
            return FetchStageOutcome(code=code, **base)
        page = Page(
            url=source_url,
            title=title,
            markdown=markdown,
            html=html,
            raw_html=raw_html,
            requested_url=source_url,
            final_url=final_url,
            status_code=status_code,
            content_type=content_type,
            etag=etag,
            last_modified=last_modified,
            retry_after=retry_after,
            metadata=metadata,
            links=links,
        )
        return FetchStageOutcome(
            code=FetchOutcomeCode.CONTENT,
            page=page,
            **base,
        )

    @staticmethod
    def _result_items(payload: dict[str, JsonValue]) -> list[dict[str, JsonValue]]:
        results = payload.get("results")
        if isinstance(results, list):
            return [item for item in results if isinstance(item, dict)]
        return [payload]

    @staticmethod
    def _markdown_from_result(item: dict[str, JsonValue], payload: dict[str, JsonValue]) -> str:
        markdown = item.get("markdown") or payload.get("markdown")
        if isinstance(markdown, dict):
            for key in ("fit_markdown", "raw_markdown", "markdown_with_citations"):
                value = markdown.get(key)
                if isinstance(value, str) and value:
                    return value
            return ""
        if isinstance(markdown, str):
            return markdown
        for key in ("content", "fit_markdown", "raw_markdown"):
            value = item.get(key)
            if isinstance(value, str) and value:
                return value
        return ""

    @staticmethod
    def _html_from_result(
        item: dict[str, JsonValue],
        payload: dict[str, JsonValue],
        content_type: str | None = None,
    ) -> str | None:
        if _media_type(content_type) in {"application/xml", "application/rss+xml", "text/xml"}:
            value = Crawl4aiExtractor._nonempty_string(item.get("html") or payload.get("html"))
            if value is not None:
                return value
        markdown = item.get("markdown") or payload.get("markdown")
        if isinstance(markdown, dict):
            value = Crawl4aiExtractor._nonempty_string(markdown.get("fit_html"))
            if value is not None:
                return value
        return Crawl4aiExtractor._first_html_value(item, payload)

    @staticmethod
    def _nonempty_string(value: object) -> str | None:
        return value if isinstance(value, str) and value.strip() else None

    @staticmethod
    def _first_html_value(item: dict[str, JsonValue], payload: dict[str, JsonValue]) -> str | None:
        for key in ("fit_html", "cleaned_html", "html"):
            value = Crawl4aiExtractor._nonempty_string(item.get(key) or payload.get(key))
            if value is not None:
                return value
        return None

    @staticmethod
    def _raw_html_from_result(item: dict[str, JsonValue], payload: dict[str, JsonValue]) -> str | None:
        value = item.get("html") or payload.get("html")
        return value if isinstance(value, str) and value.strip() else None

    def _page_from_payload(self, source_url: str, payload: dict[str, JsonValue]) -> Page | None:
        for item in self._result_items(payload):
            page, stop = self._page_from_item(source_url, payload, item)
            if stop:
                return page
        return None

    def _page_from_item(
        self,
        source_url: str,
        payload: dict[str, JsonValue],
        item: dict[str, JsonValue],
    ) -> tuple[Page | None, bool]:
        if item.get("success") is False:
            return None, False
        final_url = self._final_url(source_url, item)
        if not _is_utf8_within_limit(final_url, MAX_FINAL_URL_BYTES):
            return None, True
        markdown = self._markdown_from_result(item, payload)
        if not markdown:
            return None, False
        raw_metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        metadata = _bounded_json_mapping(raw_metadata, MAX_METADATA_ITEMS, MAX_METADATA_BYTES)
        links = _bounded_json_mapping(item.get("links"), MAX_LINK_ITEMS, MAX_LINK_BYTES)
        title = self._title_from_result(item, raw_metadata, source_url)
        content_type, etag, last_modified, retry_after = self._allowlisted_response_headers(item)
        html = self._html_from_result(item, payload, content_type)
        raw_html = self._raw_html_from_result(item, payload)
        return Page(
            url=source_url,
            title=title,
            markdown=markdown,
            html=html,
            raw_html=raw_html,
            requested_url=source_url,
            final_url=final_url,
            status_code=self._status_code(item),
            content_type=content_type,
            etag=etag,
            last_modified=last_modified,
            retry_after=retry_after,
            metadata=metadata,
            links=links,
        ), True

    @staticmethod
    def _final_url(source_url: str, item: dict[str, JsonValue]) -> str:
        for value in (item.get("redirected_url"), item.get("url"), source_url):
            if isinstance(value, str) and value:
                return value
        return source_url

    @staticmethod
    def _status_code(item: dict[str, JsonValue]) -> int | None:
        value = item.get("status_code")
        if isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 599:
            return value
        return None

    @staticmethod
    def _title_from_result(
        item: dict[str, JsonValue],
        metadata: dict[str, JsonValue],
        source_url: str,
    ) -> str:
        for value in (item.get("title"), metadata.get("title"), source_url):
            if isinstance(value, str) and value:
                return _bounded_utf8(value, MAX_TITLE_BYTES)
        return _bounded_utf8(source_url, MAX_TITLE_BYTES)

    @staticmethod
    def _allowlisted_response_headers(
        item: dict[str, JsonValue],
    ) -> tuple[str | None, str | None, str | None, str | None]:
        headers = item.get("response_headers")
        if not isinstance(headers, dict):
            return None, None, None, None
        values: dict[str, str] = {}
        entries = sorted(
            (
                (name.lower(), name, value)
                for name, value in headers.items()
                if isinstance(name, str) and name.isascii() and isinstance(value, str) and value
            ),
            key=lambda entry: (entry[0], entry[1]),
        )
        for name, _original_name, value in entries:
            if (
                name in {"content-type", "etag", "last-modified", "retry-after"}
                and name not in values
            ):
                values[name] = value
        return tuple(
            value if _is_utf8_within_limit(value, MAX_RESPONSE_HEADER_BYTES) else None
            for value in (
                values.get("content-type"),
                values.get("etag"),
                values.get("last-modified"),
                values.get("retry-after"),
            )
        )

    async def _is_safe(self, url: str) -> bool:
        try:
            is_safe = self.url_safety(url)
            if isawaitable(is_safe):
                is_safe = await is_safe
        except Exception:
            return False
        return is_safe is True

    async def _has_unsafe_final_url(self, source_url: str, final_url: str) -> bool:
        if final_url == source_url:
            return False
        if not await self._is_safe(final_url):
            logger.warning("Crawl dropped for %s: unsafe final URL", redact_url(source_url))
            return True
        return False
