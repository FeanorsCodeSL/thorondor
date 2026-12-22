"""DuckDuckGo discovery through a real browser."""
import asyncio
import re
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urlencode, urlsplit

from ..interfaces import ContentExtractor
from ..normalize import host_for, is_readable_address, normalize_url
from ..outcome_codes import FetchOutcomeCode
from ..source_schedule import BROWSER_SOURCE
from ..types import (
    DiscoveryContribution,
    DiscoveryEngineFailure,
    DiscoveryOutcome,
    DiscoveryResult,
    FetchIdentity,
    FetchOptions,
    FetchStageOutcome,
)

RESULT_PAGE_HOST = "duckduckgo.com"
COMMAND_MARKS = re.compile(r"(?<!\S)[!\\]+|!+(?!\S)")
AGES = {"day": "d", "week": "w", "month": "m", "year": "y"}
RESULT_PAGE_OPTIONS = FetchOptions(identity=FetchIdentity.REQUESTED_PAGE, settle_s=2)
VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

type PagePart = Literal["area", "item", "title", "snippet"]


@dataclass
class _Item:
    url: str = ""
    title: str = ""
    snippet: str = ""


def _asks_for_a_proof(attributes: dict[str, str]) -> bool:
    names = [*attributes.get("class", "").split(), attributes.get("data-testid", "")]
    return attributes.get("id") == "challenge-form" or any(
        name.startswith("anomaly-modal") for name in names
    )


class _ResultPage(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[_Item] = []
        self.has_area = False
        self.asks_for_a_proof = False
        self._open: list[tuple[str, PagePart | None]] = []
        self.feed(html)
        self.close()

    @property
    def _part(self) -> PagePart | None:
        return self._open[-1][1] if self._open else None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        self.asks_for_a_proof = self.asks_for_a_proof or _asks_for_a_proof(attributes)
        if tag == "span" or tag in VOID_ELEMENTS:
            self.handle_data(" ")
        if tag in VOID_ELEMENTS:
            return
        self._open.append((tag, self._start_part(tag, attributes) or self._part))

    def _start_part(self, tag: str, attributes: dict[str, str]) -> PagePart | None:
        if attributes.get("data-testid") == "mainline":
            self.has_area = True
            return "area"
        if self._part == "area" and tag == "li" and attributes.get("data-layout") == "organic":
            self.items.append(_Item())
            return "item"
        if self._part != "item":
            return None
        if tag == "a" and attributes.get("data-testid") == "result-title-a":
            self.items[-1].url = attributes.get("href", "").strip()
            return "title"
        return "snippet" if attributes.get("data-result") == "snippet" else None

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index][0] == tag:
                del self._open[index:]
                return

    def handle_data(self, data: str) -> None:
        if self._part == "title":
            self.items[-1].title += data
        elif self._part == "snippet":
            self.items[-1].snippet += data


def _is_result_address(url: str) -> bool:
    if not is_readable_address(url):
        return False
    host = host_for(url)
    return (
        urlsplit(url).scheme in {"http", "https"}
        and bool(host)
        and host != RESULT_PAGE_HOST
        and not host.endswith(f".{RESULT_PAGE_HOST}")
    )


def _shown_text(text: str) -> str:
    return " ".join(text.split())


def _results(items: Sequence[_Item], query: str) -> list[DiscoveryResult]:
    found: dict[str, _Item] = {}
    for item in items:
        if _is_result_address(item.url):
            found.setdefault(normalize_url(item.url), item)
    return [
        DiscoveryResult(
            title=_shown_text(item.title) or item.url,
            url=item.url,
            snippet=_shown_text(item.snippet),
            engine=BROWSER_SOURCE.name,
            score=1 / position,
            contributions=(
                DiscoveryContribution(query, BROWSER_SOURCE.name, position, 1 / position),
            ),
        )
        for position, item in enumerate(found.values(), start=1)
    ]


def _without_commands(query: str) -> str:
    return COMMAND_MARKS.sub("", query).strip()


def _result_page_address(query: str, freshness: str | None) -> str:
    parameters = {"ia": "web", "q": query}
    if freshness:
        parameters["df"] = AGES[freshness]
    return f"https://{RESULT_PAGE_HOST}/?{urlencode(parameters)}"


def _failure_reason(outcome: FetchStageOutcome) -> str:
    was_opened = outcome.final_url is not None
    if outcome.code == FetchOutcomeCode.RATE_LIMITED and not was_opened:
        return FetchOutcomeCode.CAPACITY_UNAVAILABLE.value
    return outcome.code.value


def _failed(reason: str) -> DiscoveryOutcome:
    return DiscoveryOutcome([], [DiscoveryEngineFailure(BROWSER_SOURCE.name, reason)])


class BrowserDiscovery:
    source = BROWSER_SOURCE.name

    def __init__(self, extractor: ContentExtractor) -> None:
        self._extractor = extractor

    async def aclose(self) -> None:
        close = getattr(self._extractor, "aclose", None)
        if close is not None:
            await close()

    async def search(self, query: str, freshness: str | None = None) -> DiscoveryOutcome:
        question = _without_commands(query)
        if not question:
            return DiscoveryOutcome([], [])
        [outcome] = await self._extractor.fetch(
            [_result_page_address(question, freshness)],
            frozenset({"raw_html"}),
            True,
            RESULT_PAGE_OPTIONS,
        )
        if outcome.page is None:
            return _failed(_failure_reason(outcome))
        page = await asyncio.to_thread(_ResultPage, outcome.page.raw_html or "")
        if page.asks_for_a_proof:
            return _failed(FetchOutcomeCode.CHALLENGE.value)
        if not page.has_area:
            return _failed("malformed_response")
        return DiscoveryOutcome(_results(page.items, query), [])
