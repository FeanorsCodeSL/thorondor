import re
from dataclasses import replace

import anyio
import pytest

from orchestrator import fakes
from orchestrator.fetch_pipeline import run_fetch
from orchestrator.markdown_cleaner import MarkdownCleanerImpl
from orchestrator.models import FetchRequest
from orchestrator.outcome_codes import FetchOutcomeCode
from orchestrator.tests.crawl4ai_stub import (
    StubbedCrawl4ai,
    page_answer,
    stubbed_extractor,
)
from orchestrator.types import FetchStageOutcome, Page


class RecordingFetcher:
    supported_capabilities = frozenset(
        {"markdown", "javascript", "links", "metadata", "raw_html", "pdf", "document"}
    )

    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    async def fetch(self, urls, capabilities, include_raw_html, options):
        self.calls.append((urls, capabilities, include_raw_html))
        return self.outcomes


class EmptyCleaner:
    def clean(self, page):
        return type("Cleaned", (), {"page": replace(page, markdown="")})()


class PassthroughCleaner:
    def clean(self, page):
        return type("Cleaned", (), {"page": page})()


class BrokenCleaner:
    def clean(self, _page):
        raise TypeError("broken cleaner")


def _content_outcome(url="https://a.test/article"):
    return FetchStageOutcome(
        requested_url=url,
        final_url="https://a.test/final",
        code=FetchOutcomeCode.CONTENT,
        status_code=200,
        content_type="text/html; charset=utf-8",
        title="Article",
        links={"internal": [{"href": "/next"}]},
        metadata={"language": "en"},
        retrieval_method="crawl4ai_browser",
        elapsed_ms=12,
        page=Page(
            url,
            "Article",
            "# Article\n\nUseful body.",
            html="<article>Useful body.</article>",
            final_url="https://a.test/final",
            status_code=200,
            content_type="text/html; charset=utf-8",
            links={"internal": [{"href": "/next"}]},
            metadata={"language": "en"},
        ),
    )


def test_fetch_returns_typed_content_and_aggregate_counts():
    fetcher = RecordingFetcher([_content_outcome()])
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: True
    deps.markdown_cleaner = PassthroughCleaner()

    response = anyio.run(
        run_fetch,
        FetchRequest(
            urls=["https://a.test/article"],
            capabilities=["markdown", "links", "metadata", "raw_html"],
        ),
        deps,
    )

    assert response.schema_version == "thorondor.fetch.v1"
    assert response.stats.requested == 1
    assert response.stats.succeeded == 1
    assert response.stats.failed == 0
    assert response.stats.outcomes[0].outcome == "content"
    result = response.results[0]
    assert result.requested_url == "https://a.test/article"
    assert result.final_url == "https://a.test/final"
    assert result.markdown == "# Article\n\nUseful body."
    assert result.raw_html == "<article>Useful body.</article>"
    assert result.links == {"internal": [{"href": "/next"}]}
    assert result.metadata == {"language": "en"}
    assert result.response_headers == {
        "content-type": "text/html; charset=utf-8"
    }
    assert fetcher.calls == [
        (
            ["https://a.test/article"],
            frozenset({"markdown", "links", "metadata", "raw_html"}),
            True,
        )
    ]


def test_fetch_reads_live_without_creating_cache_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fetcher = RecordingFetcher([_content_outcome()])
    deps = fakes.deps(extractor=fetcher)
    deps.markdown_cleaner = PassthroughCleaner()

    first = anyio.run(run_fetch, FetchRequest(urls=["https://a.test/article"]), deps)
    second = anyio.run(run_fetch, FetchRequest(urls=["https://a.test/article"]), deps)

    assert len(fetcher.calls) == 2
    assert list(tmp_path.iterdir()) == []
    assert first.results[0].outcome == "content"
    assert second.results[0].outcome == "content"


def test_fetch_falls_back_to_crawl4ai_markdown_when_html_cleaning_is_empty():
    outcome = _content_outcome()
    fetcher = RecordingFetcher([outcome])
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: True
    deps.markdown_cleaner = EmptyCleaner()

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"]),
        deps,
    )

    assert response.results[0].outcome == "content"
    assert response.results[0].markdown == "# Article\n\nUseful body."


def test_fetch_exposes_only_the_allowlisted_retry_after_header():
    outcome = replace(_content_outcome(), retry_after="120")
    fetcher = RecordingFetcher([outcome])
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: True

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"]),
        deps,
    )

    assert response.results[0].response_headers == {
        "content-type": "text/html; charset=utf-8",
        "retry-after": "120",
    }


def test_fetch_rejects_unsafe_targets_without_dispatch():
    fetcher = RecordingFetcher([])
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: False

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["http://127.0.0.1/admin"]),
        deps,
    )

    assert fetcher.calls == []
    assert response.results[0].outcome == "unsafe_target"
    assert response.stats.succeeded == 0
    assert response.stats.failed == 1


def test_fetch_reports_unsupported_capability_without_dispatch():
    fetcher = RecordingFetcher([_content_outcome()])
    fetcher.supported_capabilities = frozenset({"markdown"})
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: True

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"], capabilities=["pdf"]),
        deps,
    )

    assert fetcher.calls == []
    assert response.results[0].outcome == "unsupported_capability"


def test_fetch_preserves_terminal_failure_reason():
    fetcher = RecordingFetcher(
        [
            FetchStageOutcome(
                requested_url="https://a.test/article",
                final_url=None,
                code=FetchOutcomeCode.UPSTREAM_TIMEOUT,
                retrieval_method="crawl4ai_browser",
                elapsed_ms=50,
            )
        ]
    )
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: True

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"]),
        deps,
    )

    assert response.results[0].outcome == "upstream_timeout"
    assert response.results[0].retryable is True
    assert response.stats.outcomes[0].outcome == "upstream_timeout"
    assert response.stats.outcomes[0].count == 1


def test_fetch_maps_cleaner_failure_to_local_processing_outcome():
    fetcher = RecordingFetcher([_content_outcome()])
    deps = fakes.deps(extractor=fetcher)
    deps.crawl_url_safety = lambda _url: True
    deps.markdown_cleaner = BrokenCleaner()

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"]),
        deps,
    )

    result = response.results[0]
    assert result.outcome == "local_processing_failure"
    assert result.retryable is False
    assert result.markdown is None


def _visible_text(html: str, **_options) -> str:
    without_scripts = re.sub(r"<script>.*?</script>", "", html, flags=re.DOTALL)
    return re.sub(r"<[^>]+>", "", without_scripts)


def _text_cleaner() -> MarkdownCleanerImpl:
    return MarkdownCleanerImpl(
        extractor=_visible_text,
        extractor_name="visible-text",
        extractor_version="test",
        favor_recall=True,
        include_comments=False,
        include_tables=True,
    )


def _limited_deps(outcomes, *, limit: int, cleaner=None, **overrides):
    deps = fakes.deps(extractor=RecordingFetcher(outcomes), **overrides)
    deps.markdown_cleaner = cleaner or PassthroughCleaner()
    deps.resource_policy = replace(deps.resource_policy, max_content_bytes=limit)
    return deps


def _sized_outcome(
    markdown: str,
    html: str = "<p>short</p>",
    url: str = "https://a.test/article",
) -> FetchStageOutcome:
    outcome = _content_outcome(url)
    return replace(
        outcome,
        page=replace(outcome.page, markdown=markdown, html=html, raw_html=html),
    )


@pytest.mark.parametrize(
    ("text_bytes", "expected"),
    [(50_000, "content"), (300_000, "content_too_large")],
)
def test_five_megabyte_page_is_judged_by_the_size_of_its_text(text_bytes, expected):
    url = "https://a.test/article"
    text = "x" * text_bytes
    script = "var state = 1;" * (5_000_000 // 14)
    html = f"<html><script>{script}</script><body><p>{text}</p></body></html>"
    deps = fakes.deps(
        extractor=stubbed_extractor(
            StubbedCrawl4ai({url: page_answer(url, text, html=html)})
        )
    )
    deps.markdown_cleaner = _text_cleaner()

    response = anyio.run(run_fetch, FetchRequest(urls=[url]), deps)

    result = response.results[0]
    assert result.outcome == expected
    assert result.markdown == (text if expected == "content" else None)


@pytest.mark.parametrize(
    ("markdown", "html", "capabilities", "expected"),
    [
        ("é" * 500, "<p>short</p>", ["markdown"], "content"),
        ("é" * 500 + "x", "<p>short</p>", ["markdown"], "content_too_large"),
        ("x" * 400, "h" * 5000, ["markdown"], "content"),
        ("x" * 400, "é" * 300, ["markdown", "raw_html"], "content"),
        ("x" * 400, "é" * 300 + "x", ["markdown", "raw_html"], "content_too_large"),
    ],
    ids=(
        "text-at-the-limit",
        "text-over-the-limit",
        "html-is-not-returned",
        "text-and-raw-html-at-the-limit",
        "text-and-raw-html-over-the-limit",
    ),
)
def test_content_limit_counts_the_bytes_that_are_returned(
    markdown, html, capabilities, expected
):
    deps = _limited_deps([_sized_outcome(markdown, html)], limit=1000)

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"], capabilities=capabilities),
        deps,
    )

    result = response.results[0]
    assert result.outcome == expected
    assert (result.markdown is not None) == (expected == "content")
    assert (result.raw_html is not None) == (
        expected == "content" and "raw_html" in capabilities
    )


@pytest.mark.parametrize(
    ("crawl4ai_markdown", "cleaner", "expected"),
    [
        ("x" * 5000, _text_cleaner(), "content"),
        ("x" * 1001, EmptyCleaner(), "content_too_large"),
    ],
    ids=("cleaned-text-is-short", "replacement-text-is-long"),
)
def test_content_limit_counts_the_text_left_after_cleaning(
    crawl4ai_markdown, cleaner, expected
):
    deps = _limited_deps(
        [_sized_outcome(crawl4ai_markdown, "<article>Short article.</article>")],
        limit=1000,
        cleaner=cleaner,
    )

    response = anyio.run(
        run_fetch, FetchRequest(urls=["https://a.test/article"]), deps
    )

    assert response.results[0].outcome == expected


@pytest.mark.parametrize(
    ("html", "expected"),
    [("é" * 500, "content"), ("é" * 500 + "x", "content_too_large")],
)
def test_text_that_was_not_asked_for_does_not_count(html, expected):
    deps = _limited_deps([_sized_outcome("x" * 1001, html)], limit=1000)

    response = anyio.run(
        run_fetch,
        FetchRequest(urls=["https://a.test/article"], capabilities=["raw_html"]),
        deps,
    )

    result = response.results[0]
    assert result.outcome == expected
    assert result.markdown is None
    assert result.raw_html == (html if expected == "content" else None)


def test_oversized_page_costs_only_itself():
    large, small = "https://a.test/large", "https://a.test/small"
    deps = _limited_deps(
        [_sized_outcome("x" * 1001, url=large), _sized_outcome("Short text.", url=small)],
        limit=1000,
    )

    response = anyio.run(run_fetch, FetchRequest(urls=[large, small]), deps)

    refused, returned = response.results
    assert refused.outcome == "content_too_large"
    assert refused.retryable is False
    assert refused.status_code == 200
    assert refused.final_url == "https://a.test/final"
    assert returned.outcome == "content"
    assert returned.markdown == "Short text."
    assert (response.stats.succeeded, response.stats.failed) == (1, 1)
