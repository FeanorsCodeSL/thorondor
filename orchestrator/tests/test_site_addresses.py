from urllib.parse import parse_qs, urlsplit

import pytest

from orchestrator.site_addresses import SiteAddress, read_site_answer, site_address_for
from orchestrator.tests.site_api_samples import (
    ACCEPTED,
    ANSWER_URL,
    BY_VOTES,
    GITHUB_LIMIT,
    GITHUB_NOT_FOUND,
    MOST_VOTED_ANSWER_TEXT,
    NAMED,
    NOTHING_FOUND,
    QUESTION_TEXT,
    QUESTION_TITLE,
    QUESTION_URL,
    README_API,
    README_TEXT,
    REPOSITORY_URL,
    STACK_EXCHANGE_LIMIT,
    answer_ids_in,
    readme_of,
    stored,
    stored_answers,
    stored_question,
)

FILTER_WITH_TEXTS_AND_ANSWERS = "!FyMx1Jb1((()KCB8ELvTryVfizE_yOn2QOVSdA"
SITE_OF_HOST = {
    "stackoverflow.com": "stackoverflow",
    "www.stackoverflow.com": "stackoverflow",
    "StackOverflow.com": "stackoverflow",
    "superuser.com": "superuser",
    "serverfault.com": "serverfault",
    "askubuntu.com": "askubuntu",
    "mathoverflow.net": "mathoverflow.net",
    "unix.stackexchange.com": "unix",
    "tex.stackexchange.com": "tex",
    "meta.stackexchange.com": "meta",
}
MALFORMED = {
    "null": None,
    "a list": [],
    "a text": "text",
    "a number": 7,
    "an empty object": {},
    "items is null": {"items": None},
    "items is an object": {"items": {}},
    "an item is null": {"items": [None]},
    "an item is a text": {"items": ["text"]},
    "an item is empty": {"items": [{}]},
}
NO_QUESTION = {
    **MALFORMED,
    "nothing found": NOTHING_FOUND,
    "allowance used up": STACK_EXCHANGE_LIMIT,
    "no title": stored_question(title=None),
    "no text": stored_question(body_markdown=None),
    "answers is a text": stored_question(answers="none"),
}
NO_QUESTION_NAMED = {
    **MALFORMED,
    "nothing found": NOTHING_FOUND,
    "allowance used up": STACK_EXCHANGE_LIMIT,
    "no question": {"items": [{"answer_id": 7104}]},
    "question is null": {"items": [{"answer_id": 7104, "question_id": None}]},
    "question is a path": {"items": [{"answer_id": 7104, "question_id": "7001/../../users/1"}]},
}
NO_README = {
    **MALFORMED,
    "not found": GITHUB_NOT_FOUND,
    "allowance used up": GITHUB_LIMIT,
    "too large for the answer": readme_of(b"", encoding="none", size=2_000_000),
    "empty": readme_of(b""),
    "only white space": readme_of(b" \n\n"),
    "an image": readme_of(b"\x89PNG\r\n\x1a\n\xff\xfe\x00\x00"),
    "not base64": readme_of(b"# Tidewatch", content="!!! not base64 !!!"),
    "not even ASCII": readme_of(b"# Tidewatch", content="é"),
    "content is null": readme_of(b"# Tidewatch", content=None),
}


def _stack_exchange_request(address: SiteAddress) -> tuple[str, str, list[str], list[str]]:
    parts = urlsplit(address.url)
    query = parse_qs(parts.query)
    return f"{parts.scheme}://{parts.netloc}", parts.path, query["site"], query["filter"]


def _expected_request(path: str, site: str = "stackoverflow"):
    return "https://api.stackexchange.com", path, [site], [FILTER_WITH_TEXTS_AND_ANSWERS]


def _read(url: str, *answers: object):
    step = site_address_for(url)
    for answer in answers:
        step = read_site_answer(step, answer)
    return step


@pytest.mark.parametrize("host", SITE_OF_HOST)
@pytest.mark.parametrize(
    ("path", "read_instead"),
    [
        ("/questions/7001/why-does-it-overflow", "/2.3/questions/7001"),
        ("/q/7001", "/2.3/questions/7001"),
        ("/a/7104", "/2.3/answers/7104"),
    ],
)
def test_every_site_is_asked_by_its_own_name(host, path, read_instead):
    address = site_address_for(f"https://{host}{path}")

    assert _stack_exchange_request(address) == _expected_request(read_instead, SITE_OF_HOST[host])


@pytest.mark.parametrize(
    "path",
    (
        "/questions/7001",
        "/questions/7001/",
        "/questions/7001/why-does-it-overflow",
        "/questions/7001/why-does-it-overflow/",
        "/questions/7001/por-qu%C3%A9-se-desborda",
        "/questions/7001?noredirect=1&lq=1",
        "/questions/7001/why-does-it-overflow?answertab=votes#tab-top",
        "/questions/7001/why-does-it-overflow/7104",
        "/questions/7001/why-does-it-overflow/7104?noredirect=1#7104",
        "/q/7001",
        "/q/7001/",
        "/q/7001/42",
        "/q/7001?utm_source=letter#post-form",
    ),
)
def test_every_form_of_a_question_address_asks_for_the_question(path):
    address = site_address_for(f"https://stackoverflow.com{path}")

    assert _stack_exchange_request(address) == _expected_request("/2.3/questions/7001")


@pytest.mark.parametrize(
    "path", ("/a/7104", "/a/7104/", "/a/7104/42", "/a/7104?utm_source=letter#7104")
)
def test_every_form_of_an_answer_address_asks_for_the_answer(path):
    address = site_address_for(f"https://stackoverflow.com{path}")

    assert _stack_exchange_request(address) == _expected_request("/2.3/answers/7104")


@pytest.mark.parametrize("origin", ("http://stackoverflow.com", "https://stackoverflow.com:443"))
def test_question_address_without_encryption_or_with_the_usual_port_is_the_same_question(origin):
    address = site_address_for(f"{origin}/questions/7001")

    assert _stack_exchange_request(address) == _expected_request("/2.3/questions/7001")


@pytest.mark.parametrize(
    ("url", "read_instead"),
    [
        (REPOSITORY_URL, README_API),
        (f"{REPOSITORY_URL}/", README_API),
        (f"{REPOSITORY_URL}?tab=readme-ov-file", README_API),
        (f"{REPOSITORY_URL}#installation", README_API),
        ("https://www.github.com/example-org/tidewatch", README_API),
        (
            "https://github.com/Example-Org/tide_watch.js-2",
            "https://api.github.com/repos/Example-Org/tide_watch.js-2/readme",
        ),
    ],
)
def test_repository_address_asks_for_its_readme(url, read_instead):
    assert site_address_for(url).url == read_instead


@pytest.mark.parametrize(
    "url",
    (
        "https://stackoverflow.com/",
        "https://stackoverflow.com/questions",
        "https://stackoverflow.com/questions/",
        "https://stackoverflow.com/questions?tab=newest",
        "https://stackoverflow.com/questions/ask",
        "https://stackoverflow.com/questions/tagged/python",
        "https://stackoverflow.com/questions/tagged/7001",
        "https://stackoverflow.com/tags/python/info",
        "https://stackoverflow.com/users/7001/a-reader",
        "https://stackoverflow.com/posts/7001/revisions",
        "https://stackoverflow.com/q",
        "https://stackoverflow.com/a/",
        "https://stackoverflow.com/questions/7001x",
        "https://stackoverflow.com/questions/-7001",
        "https://stackoverflow.com/questions/٧٠٠١",
        "https://stackoverflow.com/questions/7001%2F..%2Fusers",
        "https://stackoverflow.com/questions/7001/..",
        "https://stackoverflow.com/questions/7001/%2E%2E",
        f"https://stackoverflow.com/questions/{'7' * 5_000}",
        "https://api.stackexchange.com/2.3/questions/7001?site=stackoverflow",
    ),
)
def test_other_pages_of_a_question_site_are_not_mapped(url):
    assert site_address_for(url) is None


@pytest.mark.parametrize("path", ("/questions/7001/why-does-it-overflow", "/q/7001", "/a/7104"))
@pytest.mark.parametrize(
    "origin",
    (
        "https://stackoverflow.com.evil.test",
        "https://notstackoverflow.com",
        "https://evil.test/stackoverflow.com",
        "https://stackoverflow.com@evil.test",
        "https://unix.stackexchange.com.evil.test",
        "https://notstackexchange.com",
        "https://stackexchange.com",
        "https://es.stackoverflow.com",
        "https://pt.stackoverflow.com",
        "https://ru.stackoverflow.com",
        "https://ja.stackoverflow.com",
        "https://meta.stackoverflow.com",
        "https://stackoverflow.com:8443",
        "https://unix.stackexchange.com:8443",
        "https://reader:secret@stackoverflow.com",
        "https://reader@unix.stackexchange.com",
        "https://stackoverflow.com:port",
        "https://stackoverflow.com:80",
        "https://[stackoverflow.com",
        "ftp://stackoverflow.com",
    ),
)
def test_question_address_of_another_host_is_not_mapped(origin, path):
    assert site_address_for(f"{origin}{path}") is None


@pytest.mark.parametrize(
    "path",
    (
        "/issues",
        "/issues/12",
        "/pull/12",
        "/wiki",
        "/releases",
        "/tree/main",
        "/blob/main/README.md",
    ),
)
def test_pages_below_a_repository_are_not_mapped(path):
    assert site_address_for(f"{REPOSITORY_URL}{path}") is None


@pytest.mark.parametrize(
    "path",
    (
        "/",
        "/example-org",
        "/example-org/",
        "/features",
        "/pricing",
        "/features/actions",
        "/orgs/example-org",
        "/topics/python",
        "/collections/learn-to-code",
        "/marketplace/example-app",
        "/sponsors/example-org",
        "/trending/python",
        "/settings/profile",
        "/apps/example-app",
        "/example-org/..",
        "/example-org/.",
        "/../tidewatch",
        "/example-org/tidewatch%2F..%2F..",
        "/example-org/tidewatch%3Fref=x",
        "/example-org/tide watch",
    ),
)
def test_github_page_that_is_no_repository_is_not_mapped(path):
    assert site_address_for(f"https://github.com{path}") is None


@pytest.mark.parametrize(
    "origin",
    (
        "https://github.com.evil.test",
        "https://notgithub.com",
        "https://gist.github.com",
        "https://api.github.com",
        "https://raw.githubusercontent.com",
        "https://github.com:8443",
        "https://reader:secret@github.com",
        "https://reader@github.com",
        "ftp://github.com",
    ),
)
def test_repository_address_of_another_host_is_not_mapped(origin):
    assert site_address_for(f"{origin}/example-org/tidewatch") is None


def test_question_becomes_its_title_its_text_and_its_answers():
    page = _read(QUESTION_URL, stored("stack-exchange-question"))

    assert page.url == QUESTION_URL
    assert page.title == QUESTION_TITLE
    assert page.html is None and page.raw_html is None
    positions = [
        page.markdown.index(text)
        for text in (QUESTION_TITLE, QUESTION_TEXT, MOST_VOTED_ANSWER_TEXT)
    ]
    assert positions == sorted(positions)
    assert answer_ids_in(page.markdown)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/questions/7001", [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/questions/7001/slug", [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/questions/7001/slug#tab-top", [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/questions/7001/slug/7104#7104", [NAMED, ACCEPTED, 7103, 7105, 7107]),
        ("/questions/7001/slug/7104", [NAMED, ACCEPTED, 7103, 7105, 7107]),
        ("/questions/7001/slug?noredirect=1#7104", [NAMED, ACCEPTED, 7103, 7105, 7107]),
        ("/questions/7001/slug/7105#7105", [7105, ACCEPTED, 7103, 7107, 7101]),
        ("/questions/7001/slug/7102#7102", [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/questions/7001/slug/9999#9999", [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/q/7001", [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/q/7001/7104", [ACCEPTED, 7103, 7105, 7107, 7101]),
    ],
)
def test_question_shows_the_named_the_accepted_and_then_the_most_voted_answers(path, expected):
    page = _read(f"https://stackoverflow.com{path}", stored("stack-exchange-question"))

    assert answer_ids_in(page.markdown) == expected


@pytest.mark.parametrize(
    ("path", "answer_id", "expected"),
    [
        ("/a/7104", 7104, [NAMED, ACCEPTED, 7103, 7105, 7107]),
        ("/a/7104/7105", 7104, [NAMED, ACCEPTED, 7103, 7105, 7107]),
        ("/a/7102", 7102, [ACCEPTED, 7103, 7105, 7107, 7101]),
        ("/a/7103#7103", 7103, [7103, ACCEPTED, 7105, 7107, 7101]),
    ],
)
def test_answer_address_leads_to_its_question_with_that_answer_first(path, answer_id, expected):
    url = f"https://unix.stackexchange.com{path}"
    named = {"items": [{"answer_id": answer_id, "question_id": 7001}]}

    question = _read(url, named)
    page = read_site_answer(question, stored("stack-exchange-question"))

    assert _stack_exchange_request(question) == _expected_request("/2.3/questions/7001", "unix")
    assert page.url == url
    assert page.title == QUESTION_TITLE
    assert answer_ids_in(page.markdown) == expected


@pytest.mark.parametrize("count", (0, 1, 3, 5, 6))
def test_question_shows_every_answer_up_to_five(count):
    answers = [answer for answer in stored_answers() if answer["answer_id"] in BY_VOTES[:count]]
    page = _read(QUESTION_URL, stored_question(answers=answers, accepted_answer_id=None))

    assert QUESTION_TEXT in page.markdown
    assert answer_ids_in(page.markdown) == list(BY_VOTES[: min(count, 5)])


def test_question_without_the_field_answers_is_the_question_alone():
    answer = stored("stack-exchange-question")
    del answer["items"][0]["answers"], answer["items"][0]["accepted_answer_id"]

    page = _read(QUESTION_URL, answer)

    assert page.title == QUESTION_TITLE
    assert QUESTION_TEXT in page.markdown


def test_accepted_answer_that_is_gone_leaves_the_order_of_the_votes():
    answers = [answer for answer in stored_answers() if answer["answer_id"] != ACCEPTED]

    page = _read(QUESTION_URL, stored_question(answers=answers))

    assert answer_ids_in(page.markdown) == [7103, 7105, 7107, 7101, 7106]


def test_text_with_the_line_ends_of_windows_keeps_its_paragraphs():
    question = _read(QUESTION_URL, stored_question(body_markdown="One.\r\n\r\nTwo.\r\n", answers=[]))
    readme = _read(REPOSITORY_URL, readme_of(b"# Tidewatch\r\n\r\nTwo.\r\n"))

    assert "One.\n\nTwo." in question.markdown
    assert readme.markdown == "# Tidewatch\n\nTwo.\n"


def test_half_of_a_character_never_leaves_a_text_that_cannot_be_sent():
    page = _read(QUESTION_URL, stored_question(title="Tide \ud83c?", body_markdown="Half \ud83c."))

    assert page.title.encode("utf-8") == b"Tide ??"
    assert b"Half ?." in page.markdown.encode("utf-8")


def test_repository_becomes_its_readme():
    page = _read(REPOSITORY_URL, stored("github-readme"))

    assert page.url == REPOSITORY_URL
    assert "example-org/tidewatch" in page.title
    assert page.markdown.strip() == README_TEXT
    assert page.html is None and page.raw_html is None


@pytest.mark.parametrize("path", ("README.rst", "README", "docs/README.txt"))
def test_readme_of_any_text_format_is_returned_as_it_is(path):
    text = "Tidewatch\n=========\n\n.. note:: Reads `gauges`_ &amp; levels."
    name = path.rpartition("/")[2]

    page = _read(REPOSITORY_URL, readme_of(text.encode("utf-8"), name=name, path=path))

    assert page.markdown == text


@pytest.mark.parametrize("answer", NO_QUESTION.values(), ids=NO_QUESTION)
def test_answer_without_a_question_gives_no_page(answer):
    assert _read(QUESTION_URL, answer) is None


@pytest.mark.parametrize("answer", NO_QUESTION_NAMED.values(), ids=NO_QUESTION_NAMED)
def test_answer_that_names_no_question_leads_nowhere(answer):
    assert _read(ANSWER_URL, answer) is None


@pytest.mark.parametrize("answer", NO_README.values(), ids=NO_README)
def test_answer_without_the_text_of_a_readme_gives_no_page(answer):
    assert _read(REPOSITORY_URL, answer) is None
