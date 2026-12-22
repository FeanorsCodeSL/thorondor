import asyncio
import json
from collections.abc import Mapping

import httpx

from orchestrator.clients.crawl4ai_client import Crawl4aiExtractor

NEVER = float("inf")


def page_answer(
    url: str,
    text: str,
    *,
    status: int | None = 200,
    html: str | None = None,
    cleaned_html: str | None = None,
    links: dict | None = None,
    content_type: str = "text/html",
    error_message: str = "",
    success: bool = True,
    redirected_url: str | None = None,
) -> dict:
    rendered = f"<html><body><p>{text}</p></body></html>" if html is None else html
    return {
        "success": True,
        "results": [
            {
                "success": success,
                "url": url,
                "redirected_url": redirected_url or url,
                "status_code": status,
                "error_message": error_message,
                "response_headers": {"content-type": content_type},
                "metadata": {},
                "links": links or {"internal": [], "external": []},
                "markdown": {"raw_markdown": text},
                "cleaned_html": rendered if cleaned_html is None else cleaned_html,
                "html": rendered,
            }
        ],
    }


def short_file_answer(
    url: str,
    text: str,
    *,
    content_type: str = "text/plain",
    status: int | None = 200,
    reason: str | None = None,
) -> dict:
    html = (
        '<html><head><meta name="color-scheme" content="light dark"></head><body>'
        '<pre style="word-wrap: break-word; white-space: pre-wrap;">'
        f"{text}</pre></body></html>"
    )
    return page_answer(
        url,
        f"```\n{text}\n```\n",
        html=html,
        cleaned_html=f"<html><body><pre>{text}</pre></body></html>",
        status=status,
        content_type=content_type,
        success=False,
        error_message="Blocked by anti-bot protection: "
        + (
            reason
            or f"Structural: minimal_text on small page ({len(html)} bytes, {len(text)} chars visible)"
        ),
    )


def empty_text_file_answer(url: str) -> dict:
    return page_answer(
        url,
        "\n",
        html="<html><head></head><body></body></html>",
        content_type="text/plain; charset=utf-8",
        success=False,
        error_message="Blocked by anti-bot protection: "
        "Near-empty content (39 bytes) with HTTP 200",
    )


class StubbedCrawl4ai:
    def __init__(
        self,
        answers: Mapping[str, dict] | None = None,
        seconds: Mapping[str, float] | None = None,
    ) -> None:
        self.answers = answers or {}
        self.seconds = seconds or {}
        self.sent_at: dict[str, float] = {}
        self.page_timeouts: dict[str, object] = {}
        self.open_requests = 0
        self.most_open_requests = 0

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        url = payload["urls"][0]
        self.sent_at[url] = asyncio.get_running_loop().time()
        self.page_timeouts[url] = payload["crawler_config"]["params"].get("page_timeout")
        self.open_requests += 1
        self.most_open_requests = max(self.most_open_requests, self.open_requests)
        try:
            seconds = self.seconds.get(url, 0)
            if seconds == NEVER:
                await asyncio.Event().wait()
            await asyncio.sleep(seconds)
        finally:
            self.open_requests -= 1
        answer = self.answers.get(url) or page_answer(url, f"Text of {url}")
        return httpx.Response(200, json=answer)


def stubbed_extractor(crawl4ai: StubbedCrawl4ai, **overrides: object) -> Crawl4aiExtractor:
    values = {
        "base_url": "http://crawl4ai:11235",
        "concurrency": 4,
        "timeout_s": 25,
        "respect_robots_txt": True,
        "per_host_concurrency": 1,
        "crawler_user_agent": "ThorondorBot/1.0 (+https://example.test/contact)",
        "url_safety": lambda _url: True,
        "client": httpx.AsyncClient(transport=httpx.MockTransport(crawl4ai)),
    }
    values.update(overrides)
    return Crawl4aiExtractor(**values)
