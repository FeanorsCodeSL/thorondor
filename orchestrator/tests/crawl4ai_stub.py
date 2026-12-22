import asyncio
import json
from collections import defaultdict
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass
from html import escape
from urllib.parse import urlsplit

import httpx

from orchestrator.clients.crawl4ai_client import Crawl4aiExtractor

NEVER = float("inf")
CRAWLER_USER_AGENT = "ThorondorBot/1.0 (+https://example.test/contact)"
SITE_API_HOSTS = frozenset({"api.stackexchange.com", "api.github.com"})
RESULT_PAGE_ADDRESS = "https://duckduckgo.com/"
HOSTS_KNOWN_WITHOUT_THE_QUERY = SITE_API_HOSTS | {urlsplit(RESULT_PAGE_ADDRESS).hostname}

type StubbedAnswer = dict | Callable[[str], dict | httpx.Response]


def address_of(url: str) -> str:
    parts = urlsplit(url)
    if parts.hostname in HOSTS_KNOWN_WITHOUT_THE_QUERY:
        return parts._replace(query="").geturl()
    return url


@dataclass(frozen=True)
class SentIdentity:
    user_agents: tuple[object, ...]
    check_robots_txt: object


BROWSER = SentIdentity((), False)


def crawler(
    respects_robots: bool = True, user_agent: str = CRAWLER_USER_AGENT
) -> SentIdentity:
    return SentIdentity((user_agent,), respects_robots)


def _named_user_agents(part: object) -> Iterator[object]:
    if isinstance(part, dict):
        for name, value in part.items():
            if name.casefold().replace("-", "_").startswith("user_agent"):
                yield value
            else:
                yield from _named_user_agents(value)
    elif isinstance(part, list):
        for item in part:
            yield from _named_user_agents(item)


def _sent_identity(payload: dict) -> SentIdentity:
    return SentIdentity(
        tuple(_named_user_agents(payload)),
        payload["crawler_config"]["params"].get("check_robots_txt"),
    )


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


def json_text_answer(text: str, *, formatter: str = "", **options) -> StubbedAnswer:
    escaped = escape(text, quote=False).replace("\xa0", "&nbsp;")
    head = '<meta name="color-scheme" content="light dark"><meta charset="utf-8">'
    values = {
        "html": f"<html><head>{head}</head><body><pre>{escaped}</pre>{formatter}</body></html>",
        "cleaned_html": f"<html><body><pre>{escaped}</pre></body></html>",
        "content_type": "application/json; charset=utf-8",
        **options,
    }
    return lambda url: page_answer(url, f"\n```\n{text}\n```\n\n", **values)


def json_answer(content: object, **options) -> StubbedAnswer:
    return json_text_answer(json.dumps(content, ensure_ascii=False), **options)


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


def robots_refusal(url: str) -> dict:
    return page_answer(
        url,
        "",
        html="",
        status=403,
        success=False,
        error_message="Access denied by robots.txt",
    )


class StubbedCrawl4ai:
    def __init__(
        self,
        answers: Mapping[str, StubbedAnswer] | None = None,
        seconds: Mapping[str, float] | None = None,
        closed_to_robots: Collection[str] = (),
    ) -> None:
        self.answers = answers or {}
        self.seconds = seconds or {}
        self.closed_to_robots = closed_to_robots
        self.payloads: list[dict] = []
        self.addresses: list[str] = []
        self.sent_at: dict[str, float] = {}
        self.page_timeouts: dict[str, object] = {}
        self.open_requests = 0
        self.most_open_requests = 0

    def urls_by_identity(self) -> dict[SentIdentity, list[str]]:
        urls = defaultdict(list)
        for payload in self.payloads:
            urls[_sent_identity(payload)].extend(map(address_of, payload["urls"]))
        return {identity: sorted(sent) for identity, sent in urls.items()}

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        self.payloads.append(payload)
        url = payload["urls"][0]
        address = address_of(url)
        self.addresses.append(address)
        self.sent_at[address] = asyncio.get_running_loop().time()
        self.page_timeouts[address] = payload["crawler_config"]["params"].get("page_timeout")
        self.open_requests += 1
        self.most_open_requests = max(self.most_open_requests, self.open_requests)
        try:
            seconds = self.seconds.get(address, 0)
            if seconds == NEVER:
                await asyncio.Event().wait()
            await asyncio.sleep(seconds)
        finally:
            self.open_requests -= 1
        if url in self.closed_to_robots and _sent_identity(payload).check_robots_txt:
            return httpx.Response(200, json=robots_refusal(url))
        answer = self.answers.get(address) or page_answer(url, f"Text of {url}")
        if callable(answer):
            answer = answer(url)
        return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)


def stubbed_extractor(crawl4ai: StubbedCrawl4ai, **overrides: object) -> Crawl4aiExtractor:
    values = {
        "base_url": "http://crawl4ai:11235",
        "concurrency": 4,
        "timeout_s": 25,
        "respect_robots_txt": True,
        "per_host_concurrency": 1,
        "crawler_user_agent": CRAWLER_USER_AGENT,
        "url_safety": lambda _url: True,
        "client": httpx.AsyncClient(transport=httpx.MockTransport(crawl4ai)),
    }
    values.update(overrides)
    return Crawl4aiExtractor(**values)
