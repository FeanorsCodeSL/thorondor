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
from orchestrator.types import FetchIdentity, FetchOptions, Page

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


RIVER = "<p>" + "The river authority counted every boat between spring and autumn. " * 12 + "</p>"


RIVERS = "".join(RIVER.replace("river", f"river {number}") for number in range(12))


def _markdown_of(body, crawled="Text of the crawler."):
    page = Page(URL, "Locks", crawled, html=f"<html><body>{body}</body></html>")
    return _cleaned_markdown(page)


def test_a_page_keeps_its_text_however_often_it_is_read():
    page = _fetched(_article_answer()).page

    readings = {_cleaned_markdown(page) for _ in range(8)}

    assert len(readings) == 1
    assert LONG_PARAGRAPH in readings.pop()


@pytest.mark.parametrize("following", ("", RIVER))
def test_a_notice_for_browsers_without_scripts_is_no_text_of_the_page(following):
    notice = "<noscript><h1>JavaScript is disabled</h1><p>Turn it on and reload.</p></noscript>"

    assert "JavaScript" not in _markdown_of(f"{notice}{following}", crawled="")


CODE = "async def main():\n    await asyncio.sleep(1)\n\n    print('world')"
ROWS = CODE.split("\n")


def _numbered(row, number, attribute):
    return f"<span {attribute}>{number}</span>{row}"


CODE_ON_PAGES = {
    "figure": f'<figure class="code-block"><pre><code>{CODE}</code></pre></figure>',
    "toolbar": f'<div class="code-toolbar"><pre>{CODE}</pre><div class="toolbar"><button>Copy</button></div></div>',
    "scroll box": f'<div class="clean-scrollbar"><div class="toolbar"><pre>{CODE}</pre></div></div>',
    "buttons": f"<pre><nav><button>Copy</button></nav><button>Copy</button><code>{CODE}</code></pre>",
    "rows": "<pre>" + "".join(f"<div><span>{row or ' '}</span></div>" for row in ROWS) + "</pre>",
    "row spans": "<pre>" + "".join(f'<span class="line">{row or " "}</span>' for row in ROWS) + "</pre>",
    "marked rows": "<pre>" + "".join(f'<span data-line="1">{row or " "}</span>' for row in ROWS) + "</pre>",
    "hidden numbers": "<pre>"
    + "".join(f"<div>{_numbered(row or ' ', 7, 'aria-hidden=true')}</div>" for row in ROWS)
    + "</pre>",
    "unselectable numbers": "<pre>"
    + "".join(f"<div>{_numbered(row or ' ', 7, 'style=user-select:none')}</div>" for row in ROWS)
    + "</pre>",
    "line breaks": "<pre>" + "<br>".join(ROWS) + "</pre>",
    "colors": "<pre>" + "\n".join(f"<b>{row[:9]}</b><i>{row[9:]}</i>" for row in ROWS) + "</pre>",
    "popovers": "<pre>"
    + CODE.replace("asyncio", "<span><div class='popper'><span>asyncio</span></div></span>")
    + "</pre>",
}


@pytest.mark.parametrize("block", CODE_ON_PAGES.values(), ids=CODE_ON_PAGES.keys())
def test_code_arrives_line_by_line_whatever_surrounds_it(block):
    markdown = _markdown_of(f"<article>{RIVER}{block}{RIVER}</article>")

    lines = [line.rstrip() for line in markdown.split("\n")]
    start = lines.index("```")
    assert lines[start + 1 : start + 6] == [*ROWS, "```"]
    assert "Copy" not in markdown


@pytest.mark.parametrize(
    ("block", "language"),
    (
        ('<pre><code class="hljs language-python">x = 1</code></pre>', "python"),
        ('<pre data-language="c++"><code>x = 1</code></pre>', "c++"),
        ('<pre class="lang-js">x = 1</pre>', "js"),
        ('<pre data-language="a b`c">x = 1</pre>', ""),
    ),
)
def test_code_keeps_the_name_of_its_language(block, language):
    markdown = _markdown_of(f"<article>{RIVER}{block}{RIVER}</article>")

    assert f"\n\n```{language}\nx = 1\n```\n\n" in markdown


@pytest.mark.parametrize(
    "body",
    (
        f"<ul><li>Expected output:<pre>{CODE}</pre></li><li>Then stop.</li></ul>",
        f"<dl><dt>Name</dt><dd>Expected output:<pre>{CODE}</pre>Then stop.</dd></dl>",
        f"<blockquote class='example'><pre>{CODE}</pre></blockquote>",
    ),
    ids=("list", "definition", "quote"),
)
def test_a_block_of_code_never_starts_behind_text(body):
    markdown = _markdown_of(f"<article>{RIVER}{body}{RIVER}</article>")

    assert f"\n\n```\n{CODE}\n```\n" in markdown
    assert markdown.count("```") == 2


def test_code_with_a_fence_of_its_own_gets_a_longer_one():
    code = "Write this:\n```python\nx = 1\n```"

    markdown = _markdown_of(f"<article>{RIVER}<pre>{code}</pre>{RIVER}</article>")

    assert f"\n\n````\n{code}\n````\n\n" in markdown


def test_equal_blocks_of_code_all_arrive():
    blocks = "".join(f"<h2>Step {number}</h2><p>Run it.</p><pre>{CODE}</pre>" for number in range(5))

    assert _markdown_of(f"<article>{RIVER}{blocks}</article>").count(CODE) == 5


@pytest.mark.parametrize(
    "code",
    (
        "<code>CREATE\n  TABLE</code>",
        "<a href='/create'><code class='literal'>CREATE\n  <em>TABLE</em></code></a>",
    ),
    ids=("plain", "in a link"),
)
def test_inline_code_over_two_lines_stays_in_its_sentence(code):
    sentence = f"Without another default, {code} makes an InnoDB table."

    markdown = _markdown_of(f"<article>{RIVER}<p>{sentence}</p></article>")

    assert "```" not in markdown
    line = next(line for line in markdown.split("\n") if "Without another default" in line)
    assert "CREATE" in line and "TABLE" in line and line.endswith("makes an InnoDB table.")


@pytest.mark.parametrize(
    "body",
    (
        "<p>Run {code} to go back.</p>",
        "<ul><li>Run {code} to go back.</li></ul>",
        "<dl><dt>Back</dt><dd>Run {code} to go back.</dd></dl>",
        "<div>Run {code} to go back.</div>",
    ),
    ids=("paragraph", "list", "definition", "box"),
)
def test_words_marked_inside_inline_code_stay_in_their_place(body):
    code = "<code>zfs rollback <em>snapshot</em> <b>-r</b></code>"

    markdown = _markdown_of(f"<article>{RIVER}{body.format(code=code)}{RIVER}</article>")

    assert "`zfs rollback snapshot -r` to go back." in markdown


def test_code_to_embed_a_player_is_not_added_to_the_text():
    embed = "<b><code><b>&lt;</b>iframe src='https://example.test/player'<b>&gt;</b></code></b>"
    box = f"<div class='tool'><label>Embed</label>{embed}</div>"

    assert "iframe" not in _markdown_of(f"<article>{RIVER}{box}{RIVER}</article>")


@pytest.mark.parametrize(
    "sample",
    (
        f"<div class='sample'><code>{CODE}</code><div class='editor'>Open the editor</div></div>",
        f"<div class='tabs'>Python<code><pre>{CODE}</pre></code></div>",
        f"<p>Run this: <code>{CODE.replace(chr(10), '<br>')}</code></p>",
    ),
    ids=("beside an editor", "around a block", "line breaks in a paragraph"),
)
def test_a_program_in_a_code_element_keeps_its_lines(sample):
    markdown = _markdown_of(f"<article>{RIVER}{sample}{RIVER}</article>")

    lines = [line.rstrip() for line in markdown.split("\n")]
    start = next(number for number, line in enumerate(lines) if line.endswith(ROWS[0]))
    assert [line for line in lines[start:start + 5] if line][1:3] == [ROWS[1], ROWS[3]]


def test_a_text_file_is_returned_as_it_is():
    text = "# Title\n\nA line with `code` and *stars*.\n\n    indented"

    assert _markdown_of(f"<pre>{text}</pre>") == text


@pytest.mark.parametrize(
    "name",
    ("id='cookies'", "id='related-objects'", "class='expandable-callout'"),
)
def test_a_section_with_code_is_kept_whatever_its_name(name):
    section = f"<section {name}><h2>Going on</h2><p>Read them like this:</p><pre>{CODE}</pre></section>"
    rest = f"<section id='start'><h2>Start</h2>{RIVERS}<pre>first()</pre></section>"

    markdown = _markdown_of(f"<main>{rest}{section}</main>")

    assert "Read them like this:" in markdown
    assert CODE in markdown


def test_code_in_reader_comments_does_not_bring_the_comments_back():
    article = f"<article><h1>Locks</h1>{RIVERS}<pre>first()</pre></article>"
    comments = f"<div id='comments'><p>I would rather write this:</p><pre>{CODE}</pre></div>"

    markdown = _markdown_of(f"{article}{comments}")

    assert "first()" in markdown
    assert "I would rather" not in markdown


def test_names_that_only_describe_the_look_do_not_remove_a_note():
    look = "my-4 [&_[data-component-part='callout-icon']]:mt-px"
    note = f"<div class=\"{look}\"><p>Never run this command on a mounted volume.</p></div>"

    assert "Never run this command" in _markdown_of(f"<article>{RIVERS}{note}{RIVER}</article>")


def test_a_table_with_code_stays_a_table():
    table = "<table><tr><th>Name</th><th>Command</th></tr><tr><td>Go</td><td><pre>run it</pre></td></tr></table>"

    assert "| Go | `run it` |" in _markdown_of(f"<article>{RIVER}{table}{RIVER}</article>")


def _paragraphs(subject, count):
    return "".join(
        f"<p>{subject} number {number} passed the lock in the morning, and the river authority "
        "wrote its length, its cargo and its harbour into the book.</p>"
        for number in range(count)
    )


def test_a_small_part_with_a_telling_name_does_not_replace_the_page():
    chapters = [
        f"<div id='chapter-{number}'><h2>Chapter {number}</h2>{_paragraphs(f'Boat {number}', 14)}</div>"
        for number in range(9)
    ]
    named = f"<div id='content'><h2>Content</h2>{_paragraphs('Barge', 22)}</div>"

    markdown = _markdown_of("".join([*chapters[:4], named, *chapters[4:]]))

    for sentence in ("## Chapter 0", "Barge number 21 passed", "## Chapter 8", "Boat 8 number 13 passed"):
        assert sentence in markdown


def test_reader_comments_do_not_make_the_article_look_incomplete():
    article = f"<article><h1>Locks</h1>{_paragraphs('Boat', 25)}</article>"
    comments = f"<div class='comments'>{_paragraphs('Reader', 200)}</div>"

    markdown = _markdown_of(f"{article}{comments}")

    assert "Boat number 24 passed" in markdown
    assert "Reader number" not in markdown


def test_a_page_of_links_keeps_the_text_that_was_found_first():
    links = "".join(f"<li><a href='/{n}'>Another story about river number {n}</a></li>" for n in range(90))

    markdown = _markdown_of(f"<article><h1>Locks</h1>{RIVER}</article><div class='more'><ul>{links}</ul></div>")

    assert "counted every boat" in markdown
    assert "Another story" not in markdown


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
