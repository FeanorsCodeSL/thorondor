import re
from urllib.parse import parse_qs, urlsplit

import pytest

from orchestrator.clients.browser_discovery import BrowserDiscovery
from orchestrator.source_schedule import BROWSER_SOURCE
from orchestrator.tests.crawl4ai_stub import (
    BROWSER,
    RESULT_PAGE_ADDRESS,
    StubbedCrawl4ai,
    stubbed_extractor,
)
from orchestrator.tests.duckduckgo_stub import (
    AREA_OF_THE_RESULTS,
    BROWSER_BACKUP,
    EMPTY_LIST,
    OTHER_FAILURES,
    PAGE_WITHOUT_THE_AREA,
    REFUSALS,
    TIMED_OUT,
    item,
    opened_result_pages,
    page_of,
    questions_of_the_browser,
    result_page,
    shown,
    stored,
    stubbed_browser_page,
)
from orchestrator.tests.searxng_stub import QUESTION, web_result
from orchestrator.tests.virtual_time import run_in_virtual_time
from orchestrator.types import (
    DiscoveryContribution,
    DiscoveryEngineFailure,
    DiscoveryOutcome,
    FetchIdentity,
    FetchOptions,
)

STORED_RESULTS = [
    (
        "https://warm-house.test/guides/cold-climate",
        "Heat pumps in a cold climate - Warm House",
        "A heat pump moves warmth from the outside air, even on a frosty day.",
    ),
    (
        "https://frost-notes.test/read?topic=defrost&page=2",
        "Defrost & airflow: why \"steam\" isn't a fault",
        "Below <5 °C> the outdoor unit melts its own ice. Pumps pause for minutes.",
    ),
    ("http://old-forum.test/thread/17", "Thread 17: noisy unit at night", ""),
    (
        "https://kaltluft.test/waerme/pumpe",
        "Wärme aus kalter Luft",
        "Grüße aus dem Heizungskeller.",
    ),
]
FIRST = web_result("https://first.test/page", "First title", "First snippet")
LAST = web_result("https://last.test/page", "Last title", "Last snippet")
MAX_CONTENT_BYTES = 262_144


def numbered(count):
    return [
        web_result(f"https://site-{index}.test/page", f"Title {index}", f"Snippet {index}")
        for index in range(count)
    ]


def ask(answer, query=QUESTION, freshness=None, **extractor_options):
    crawl4ai = stubbed_browser_page(answer)
    browser = BrowserDiscovery(stubbed_extractor(crawl4ai, **extractor_options))
    outcome, _ = run_in_virtual_time(browser.search, query, freshness)
    return outcome, crawl4ai


def read(html):
    outcome, _ = ask(shown(html))
    assert outcome.unresponsive_engines == []
    return [(result.url, result.title, result.snippet) for result in outcome.results]


def as_read(*results):
    return [(result["url"], result["title"], result["content"]) for result in results]


def test_browser_is_a_source_of_the_provider_duckduckgo():
    assert (
        BROWSER_SOURCE.name,
        BROWSER_SOURCE.group,
        BROWSER_SOURCE.pause_s,
        BROWSER_SOURCE.max_jitter_s,
        BROWSER_SOURCE.allowance,
        BROWSER_SOURCE.provider,
    ) == (BROWSER_BACKUP, "backup", 30, 0, None, "duckduckgo")
    assert BrowserDiscovery(stubbed_extractor(StubbedCrawl4ai())).source == BROWSER_BACKUP


def test_stored_result_page_gives_its_web_results_in_order():
    assert read(stored("result-page")) == STORED_RESULTS


@pytest.mark.parametrize("change", ["", ' class="x{0}"'], ids=["no classes", "other classes"])
def test_class_names_do_not_matter(change):
    changed = re.sub(
        r'\sclass="([^"]*)"',
        lambda found: change.format(found[1][::-1]),
        stored("result-page"),
    )

    assert read(changed) == STORED_RESULTS


@pytest.mark.parametrize("count", [1, 10, 40])
def test_every_result_of_a_page_is_read(count):
    results = numbered(count)

    assert read(page_of(results)) == as_read(*results)


def test_result_page_above_the_limit_for_returned_content_is_read():
    script = f"<script>{'x' * MAX_CONTENT_BYTES}</script>"

    assert read(result_page(item(FIRST), beside_the_list=script)) == as_read(FIRST)


def test_results_have_rank_scores_and_name_the_browser():
    outcome, _ = ask(shown(page_of(numbered(4))))

    assert [result.score for result in outcome.results] == [1, 1 / 2, 1 / 3, 1 / 4]
    assert [result.engine for result in outcome.results] == [BROWSER_BACKUP] * 4
    assert [result.contributions for result in outcome.results] == [
        (DiscoveryContribution(QUESTION, BROWSER_BACKUP, position, 1 / position),)
        for position in (1, 2, 3, 4)
    ]


@pytest.mark.parametrize(
    "text",
    [
        'Pumps & "fans" <outside> aren\'t 5 € dear',
        "Write &lt;b&gt; as &amp;lt;b&amp;gt;",
        "Größe, 京都 and 🔥",
        "C:\\heat > /dev/null",
    ],
)
def test_text_is_read_as_a_person_sees_it(text):
    result = web_result("https://a.test/?a=1&b=2&copy=3", text, text)

    assert read(page_of([result])) == as_read(result)


@pytest.mark.parametrize("layout", ["ad", "related_searches", "videos", "news", "images"])
def test_items_that_are_no_web_result_are_left_out(layout):
    other = web_result("https://other.test/page", "Other title", "Other snippet")

    page = result_page(item(FIRST), item(other, layout), item(LAST))

    assert read(page) == as_read(FIRST, LAST)


@pytest.mark.parametrize(
    "address",
    [
        "https://duckduckgo.com/y.js?ad_domain=shop.test&rut=1",
        "https://duckduckgo.com/?q=heat&ia=web",
        "https://DuckDuckGo.com/about",
        "https://links.duckduckgo.com/y.js?ad_domain=shop.test",
        "//duckduckgo.com/l/?uddg=https%3A%2F%2Fshop.test",
        "/?q=heat%20site%3Aa.test",
        "?q=heat",
        "#",
        "",
        "https://[half/page",
        "https://a.test:port/page",
    ],
)
def test_links_to_duckduckgo_and_broken_links_are_left_out(address):
    page = page_of([FIRST, web_result(address, "Title", "Snippet"), LAST])

    assert read(page) == as_read(FIRST, LAST)


@pytest.mark.parametrize(
    "address",
    [
        "https://notduckduckgo.com/page",
        "https://duckduckgo.com.other.test/page",
        "https://a.test/duckduckgo.com",
        "https://a.test/?next=https://duckduckgo.com/",
    ],
)
def test_links_that_only_mention_duckduckgo_stay(address):
    result = web_result(address, "Title", "Snippet")

    assert read(page_of([result])) == as_read(result)


def test_date_before_a_snippet_does_not_run_into_its_text():
    dated = (
        '<div data-result="snippet"><div><span><span>Sep 15, 2026</span>'
        "<span>Two <b>pump</b>s keep a house warm.</span></span></div></div></article>"
    )
    undated = web_result("https://dated.test/page", "Dated title")

    [(_url, _title, snippet)] = read(result_page(item(undated).replace("</article>", dated)))

    assert snippet == "Sep 15, 2026 Two pumps keep a house warm."


def test_address_that_the_page_lists_twice_is_one_result():
    again = web_result(FIRST["url"], "Another title", "Another snippet")

    assert read(page_of([FIRST, LAST, again])) == as_read(FIRST, LAST)


def test_result_without_a_snippet_does_not_take_the_snippet_of_a_neighbour():
    silent = web_result("https://silent.test/page", "Silent title")

    assert read(page_of([FIRST, silent, LAST])) == as_read(FIRST, silent, LAST)


@pytest.mark.parametrize(
    "damaged",
    [
        '<li data-layout="organic"></li>',
        '<li data-layout="organic"><article><h2>No link</h2></article></li>',
        '<li data-layout="organic"><div data-result="snippet">No title</div></li>',
        '<li data-layout="organic"><a data-testid="result-title-a">No address</a></li>',
        '<li data-layout="organic"><a href data-testid="result-title-a">No value</a></li>',
        "<li data-layout><a href class data-testid>No values</a></li>",
        "<li><p>No layout &#xffffffff; </b></i></li>",
    ],
)
def test_damaged_item_costs_only_itself(damaged):
    assert read(result_page(item(FIRST), damaged, item(LAST))) == as_read(FIRST, LAST)


def test_page_that_breaks_off_gives_the_results_before_the_break():
    page = page_of(numbered(4))
    complete = as_read(*numbered(4))
    crawl4ai = StubbedCrawl4ai()
    browser = BrowserDiscovery(stubbed_extractor(crawl4ai))
    cuts = [page[:end] for end in range(1, len(page), 23)]

    async def scenario():
        outcomes = []
        for cut in cuts:
            crawl4ai.answers = {RESULT_PAGE_ADDRESS: shown(cut)}
            outcomes.append(await browser.search(QUESTION))
        return outcomes

    outcomes, _ = run_in_virtual_time(scenario)

    for cut, outcome in zip(cuts, outcomes, strict=True):
        results = [(result.url, result.title, result.snippet) for result in outcome.results]
        whole_items = cut.count("</li>")
        assert results[:whole_items] == complete[:whole_items], cut[-60:]
        assert [url for url, *_ in results] == [url for url, *_ in complete[: len(results)]]
        assert len(results) <= whole_items + 1
        assert [failure.reason for failure in outcome.unresponsive_engines] == (
            [] if AREA_OF_THE_RESULTS in cut else ["malformed_response"]
        )


@pytest.mark.parametrize(
    "query",
    [
        QUESTION,
        'c++ & rust: 100% "safe"? #tag',
        "cocido madrileño",
        "京都の紅葉 🍁",
        "a=b&ia=images&q=other/path\\end",
    ],
)
def test_question_is_opened_on_the_result_page(query):
    _, crawl4ai = ask(EMPTY_LIST, query)

    [address] = opened_result_pages(crawl4ai)
    parts = urlsplit(address)
    assert (parts.scheme, parts.netloc, parts.path, parts.fragment) == (
        "https",
        "duckduckgo.com",
        "/",
        "",
    )
    assert parse_qs(parts.query, keep_blank_values=True) == {"ia": ["web"], "q": [query]}


@pytest.mark.parametrize(
    ("query", "asked"),
    [
        ("!g heat pumps", "g heat pumps"),
        ("heat pumps !w", "heat pumps w"),
        ("heat g! pumps", "heat g pumps"),
        ("\\heat pumps", "heat pumps"),
        ("heat \\pumps", "heat pumps"),
        ("!\\!heat pumps!!", "heat pumps"),
        ("! heat \\ pumps !", "heat  pumps"),
        ("\u3000!g\u3000heat", "g\u3000heat"),
        ("a!b C:\\heat x != y", "a!b C:\\heat x = y"),
    ],
)
def test_question_reaches_duckduckgo_without_its_commands(query, asked):
    outcome, crawl4ai = ask(shown(page_of([FIRST])), query)

    assert questions_of_the_browser(crawl4ai) == [asked]
    [result] = outcome.results
    assert [item.subquery for item in result.contributions] == [query]


@pytest.mark.parametrize("query", ["!", "\\", "!! \\ !"])
def test_question_of_nothing_but_command_marks_opens_no_page(query):
    outcome, crawl4ai = ask(EMPTY_LIST, query)

    assert outcome == DiscoveryOutcome([], [])
    assert crawl4ai.payloads == []


@pytest.mark.parametrize(
    ("freshness", "df"), [("day", "d"), ("week", "w"), ("month", "m"), ("year", "y")]
)
def test_freshness_limits_the_age_of_the_results(freshness, df):
    _, crawl4ai = ask(EMPTY_LIST, freshness=freshness)

    [address] = opened_result_pages(crawl4ai)
    assert parse_qs(urlsplit(address).query) == {"ia": ["web"], "q": [QUESTION], "df": [df]}


@pytest.mark.parametrize("respects_robots", [True, False])
def test_result_page_is_opened_like_a_browser_and_settles_for_two_seconds(respects_robots):
    _, crawl4ai = ask(EMPTY_LIST, respect_robots_txt=respects_robots)

    assert crawl4ai.urls_by_identity() == {BROWSER: [RESULT_PAGE_ADDRESS]}
    [payload] = crawl4ai.payloads
    assert payload["crawler_config"]["params"]["delay_before_return_html"] == 2


def test_result_page_is_read_without_a_site_api():
    extractor = stubbed_extractor(stubbed_browser_page(EMPTY_LIST))
    seen = []

    class ObservedExtractor:
        async def fetch(self, urls, capabilities, include_raw_html, options):
            seen.append((len(urls), options))
            return await extractor.fetch(urls, capabilities, include_raw_html, options)

    run_in_virtual_time(BrowserDiscovery(ObservedExtractor()).search, QUESTION)

    assert seen == [(1, FetchOptions(identity=FetchIdentity.REQUESTED_PAGE, settle_s=2))]


def failure_of(answer, **extractor_options):
    outcome, crawl4ai = ask(answer, **extractor_options)
    assert outcome.results == []
    assert len(crawl4ai.payloads) == 1
    [failure] = outcome.unresponsive_engines
    assert failure.engine == BROWSER_BACKUP
    return failure


@pytest.mark.parametrize(("answer", "reason"), REFUSALS.values(), ids=REFUSALS)
def test_refusal_names_the_browser_and_the_outcome(answer, reason):
    assert failure_of(answer) == DiscoveryEngineFailure(BROWSER_BACKUP, reason)


@pytest.mark.parametrize("status", [200, 202])
@pytest.mark.parametrize("area", ["", result_page()], ids=["no area", "empty area"])
@pytest.mark.parametrize(
    "proof",
    [
        '<form id="challenge-form" action="/anomaly.js"><button>Send</button></form>',
        '<div class="aQ1 anomaly-modal__title">One small task before the list.</div>',
        '<section data-testid="anomaly-modal"><p>One small task before the list.</p></section>',
    ],
    ids=["form", "class", "test id"],
)
def test_page_that_asks_for_a_proof_is_a_challenge(status, area, proof):
    page = f"<html><body>{proof}{area}</body></html>"

    assert failure_of(shown(page, status=status)).reason == "challenge"


def test_words_of_a_challenge_in_a_script_or_a_result_are_no_challenge():
    result = web_result(
        "https://a.test/anomaly-modal",
        'What is id="challenge-form"?',
        "One class starts with anomaly-modal, and a button proves that you are a person.",
    )
    script = "<script>const parts = '<form id=\"challenge-form\" class=\"anomaly-modal\">'</script>"
    style = "<style>.anomaly-modal__mask { display: none }</style>"

    assert read(result_page(item(result), beside_the_list=script + style)) == as_read(result)


@pytest.mark.parametrize(
    "answer",
    [
        PAGE_WITHOUT_THE_AREA,
        shown("<html><body><ol>" + item(FIRST) + "</ol></body></html>"),
        shown(""),
    ],
    ids=["another page", "results outside the area", "no HTML"],
)
def test_page_without_the_area_of_the_results_is_malformed(answer):
    assert failure_of(answer).reason == "malformed_response"


@pytest.mark.parametrize(
    "items",
    [
        (),
        ("<li><p>No results for this question.</p></li>",),
        (item(FIRST, "ad"), item(LAST, "related_searches")),
    ],
    ids=["no items", "only a notice", "only other items"],
)
def test_area_without_results_is_an_empty_answer(items):
    assert read(result_page(*items)) == []


def test_timeout_is_told_apart_from_the_other_failures():
    assert "timeout" in failure_of(TIMED_OUT).reason
    for answer in OTHER_FAILURES.values():
        reason = failure_of(answer).reason
        assert "timeout" not in reason
        assert reason not in {"challenge", "rate_limited"}


def test_results_behind_an_unsafe_redirect_are_not_read():
    answer = shown(page_of([FIRST]), redirected_url="http://intranet.test/")

    failure_of(answer, url_safety=lambda url: "intranet" not in url)
