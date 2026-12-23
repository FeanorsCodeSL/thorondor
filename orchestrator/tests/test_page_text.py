import anyio
import pytest
import trafilatura

from orchestrator import fakes
from orchestrator.evidence_metadata import extract_document_metadata
from orchestrator.markdown_cleaner import MarkdownCleanerImpl
from orchestrator.models import MapRequest
from orchestrator.outcome_codes import FetchOutcomeCode
from orchestrator.site_pipeline import run_map
from orchestrator.tests.crawl4ai_stub import (
    StubbedCrawl4ai,
    page_answer,
    stubbed_extractor,
)
from orchestrator.types import FetchIdentity, FetchOptions

URL = "https://a.test/guide"
REQUESTED_PAGE = FetchOptions(identity=FetchIdentity.REQUESTED_PAGE)
LONG_PARAGRAPH = (
    "The river authority measured the traffic of every lock between spring and autumn. " * 12
    + "The last lock closed in November."
)
COMMAND = "zfs rollback -r tank/example@snap1"
ARTICLE_HEAD = (
    '<html lang="en"><head><title>Locks of the river</title>'
    '<meta property="article:published_time" content="2026-03-04T10:00:00Z">'
    '<meta name="author" content="River Authority">'
    "<script>window.settings = {};</script></head>"
)
ARTICLE_BODY = (
    f"<article><h1>Locks of the river</h1><p>{LONG_PARAGRAPH}</p>"
    "<h2>Going back</h2><p>Run the following command to go back to the snapshot:</p>"
    '<pre><span></span>zfs<span class="w"> </span>rollback<span class="w"> </span>'
    '-r<span class="w"> </span>tank/example@snap1\n</pre></article>'
)


def _fetched(answer):
    extractor = stubbed_extractor(StubbedCrawl4ai({URL: answer}))
    return anyio.run(extractor.fetch, [URL], frozenset({"markdown"}), False, REQUESTED_PAGE)[0]


def _article_answer():
    answer = page_answer(
        URL,
        LONG_PARAGRAPH,
        html=f"{ARTICLE_HEAD}<body>{ARTICLE_BODY}</body></html>",
        cleaned_html=f"<html><body>{ARTICLE_BODY}</body></html>",
    )
    answer["results"][0]["fit_html"] = (
        f"<html><body><article><p>{LONG_PARAGRAPH[:500]}...</p><pre>zfs</pre></article></body></html>"
    )
    return answer


def _cleaned_markdown(page):
    cleaner = MarkdownCleanerImpl(
        extractor=trafilatura.extract,
        extractor_name="trafilatura",
        extractor_version=trafilatura.__version__,
        favor_recall=True,
        include_comments=False,
        include_tables=True,
        deduplicate=True,
    )
    return cleaner.clean(page).page.markdown


def test_long_paragraphs_headings_and_commands_of_a_page_arrive_whole():
    markdown = _cleaned_markdown(_fetched(_article_answer()).page)

    assert LONG_PARAGRAPH in markdown
    assert COMMAND in markdown
    assert "## Going back" in markdown
    assert "..." not in markdown


def test_date_author_and_language_come_from_the_head_of_the_page():
    metadata = extract_document_metadata(_fetched(_article_answer()).page)

    assert metadata.get("published_at").value == "2026-03-04T10:00:00Z"
    assert metadata.get("published_at").source == "html_meta"
    assert metadata.get("author").value == "River Authority"
    assert metadata.get("language").value == "en"


def test_short_page_whose_script_names_a_captcha_is_content():
    text = "The library opens at nine and closes at eight in the evening."
    answer = page_answer(
        URL,
        text,
        html=(
            '<html><head><script src="https://a.test/captcha.js"></script></head>'
            f"<body><p>{text}</p></body></html>"
        ),
        cleaned_html=f"<html><body><p>{text}</p></body></html>",
    )

    assert _fetched(answer).code == FetchOutcomeCode.CONTENT


def test_page_of_scripts_alone_is_an_empty_shell():
    answer = page_answer(
        URL,
        "",
        html='<html><body><div id="app"></div><script src="/app.js"></script></body></html>',
        cleaned_html='<html><body><div id="app"></div></body></html>',
    )

    assert _fetched(answer).code == FetchOutcomeCode.EMPTY_SHELL


def _link(url):
    return {
        "href": url,
        "text": f"Link to {url}",
        "title": "",
        "base_domain": "example.com",
        "head_data": None,
        "head_extraction_status": None,
        "head_extraction_error": None,
        "intrinsic_score": None,
        "contextual_score": None,
        "total_score": None,
    }


def test_map_finds_every_link_of_a_page_and_the_links_of_the_site_first():
    seed = "https://example.com/"
    inside = [f"https://example.com/docs/{number}" for number in range(90)]
    outside = [f"https://other.test/{number}" for number in range(30)]
    answer = page_answer(
        seed,
        "Start page.",
        links={
            "external": [_link(url) for url in outside],
            "internal": [_link(url) for url in [*inside, inside[0]]],
        },
    )
    deps = fakes.deps(extractor=stubbed_extractor(StubbedCrawl4ai({seed: answer})))

    response = anyio.run(
        run_map,
        MapRequest(url=seed, sitemap="skip", max_pages=1, max_discovered_urls=100),
        deps,
    )

    found = [record.url for record in response.urls]
    assert found == [seed, *inside, *outside[:9]]
    assert response.stats.discovery_limit_omitted == 21


@pytest.mark.parametrize(
    "links",
    (
        None,
        [],
        {"internal": None},
        {"internal": ["https://example.com/a", {"href": 7}, {"href": ""}, {}]},
    ),
)
def test_malformed_links_are_left_out(links):
    answer = page_answer(URL, "Text of the page.")
    answer["results"][0]["links"] = links

    outcome = _fetched(answer)

    assert outcome.code == FetchOutcomeCode.CONTENT
    assert outcome.link_targets == ()
