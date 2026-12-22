import re
from collections.abc import Iterable, Mapping
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

from orchestrator.tests.crawl4ai_stub import (
    RESULT_PAGE_ADDRESS,
    StubbedAnswer,
    StubbedCrawl4ai,
    address_of,
    page_answer,
)

BROWSER_BACKUP = "duckduckgo-browser"
SAMPLES = Path(__file__).parent / "fixtures" / "duckduckgo"
AREA_OF_THE_RESULTS = '<div data-testid="mainline">'
ATTRIBUTES_THAT_CRAWL4AI_CLEANS_AWAY = re.compile(r'\s(?:class|id|data-[a-z-]+)="[^"]*"')


def stored(name: str) -> str:
    return (SAMPLES / f"{name}.html").read_text(encoding="utf-8")


def item(result: Mapping[str, str], layout: str = "organic") -> str:
    url, title, snippet = (escape(result[part]) for part in ("url", "title", "content"))
    shown_snippet = (
        f'<div data-result="snippet"><div><span><span>{snippet}</span></span></div></div>'
        if snippet
        else ""
    )
    return (
        f'<li data-layout="{layout}"><article data-testid="result" data-nrn="result">'
        '<a href="/?q=heat+site:one.test" data-testid="result-extras-site-search-link">'
        '<img src="/icon.ico"></a>'
        f'<a href="{url}" data-testid="result-extras-url-link">Open</a>'
        f'<h2><a href="{url}" rel="noopener" data-testid="result-title-a">'
        f"<span>{title}</span></a></h2>{shown_snippet}</article></li>"
    )


def result_page(*items: str, beside_the_list: str = "") -> str:
    return (
        "<html><head><title>heat at DuckDuckGo</title></head><body>"
        f'{beside_the_list}{AREA_OF_THE_RESULTS}<ol>{"".join(items)}</ol></div></body></html>'
    )


def page_of(results: Iterable[Mapping[str, str]]) -> str:
    return result_page(*map(item, results))


def shown(html: str, **options: object) -> StubbedAnswer:
    return lambda url: page_answer(
        url,
        "Text of the page",
        html=html,
        cleaned_html=ATTRIBUTES_THAT_CRAWL4AI_CLEANS_AWAY.sub("", html),
        **options,
    )


def failed(error_message: str, status: int | None = None) -> StubbedAnswer:
    return lambda url: page_answer(
        url, "", html="", status=status, success=False, error_message=error_message
    )


def unreachable(_url: str) -> httpx.Response:
    raise httpx.ConnectError("connection refused")


def too_busy(_url: str) -> httpx.Response:
    return httpx.Response(429)


EMPTY_LIST = shown(result_page())
PAGE_WITHOUT_THE_AREA = shown("<html><body><p>Search without being followed.</p></body></html>")
TIMED_OUT = failed("Page.goto: Timeout 15000ms exceeded.")
REFUSALS = {
    "challenge seen by Crawl4AI": (
        failed("Blocked by anti-bot protection: Akamai block (Reference #)", 403),
        "challenge",
    ),
    "challenge shown as a page": (shown(stored("challenge-page")), "challenge"),
    "too many requests": (failed("HTTP 429", 429), "rate_limited"),
}
OTHER_FAILURES = {
    "page without the area": PAGE_WITHOUT_THE_AREA,
    "Crawl4AI is down": unreachable,
    "Crawl4AI is too busy": too_busy,
}
FAILURES = {
    **{name: answer for name, (answer, _reason) in REFUSALS.items()},
    **OTHER_FAILURES,
    "timeout": TIMED_OUT,
}


def stubbed_browser_page(answer: StubbedAnswer, seconds: float = 0) -> StubbedCrawl4ai:
    return StubbedCrawl4ai({RESULT_PAGE_ADDRESS: answer}, {RESULT_PAGE_ADDRESS: seconds})


def opened_result_pages(crawl4ai: StubbedCrawl4ai) -> list[str]:
    return [
        url
        for payload in crawl4ai.payloads
        for url in payload["urls"]
        if address_of(url) == RESULT_PAGE_ADDRESS
    ]


def questions_of_the_browser(crawl4ai: StubbedCrawl4ai) -> list[str]:
    return [parse_qs(urlsplit(url).query)["q"][0] for url in opened_result_pages(crawl4ai)]
