"""Machine-readable addresses of sites whose normal pages refuse programs or hide their text."""
import re
from base64 import b64decode
from dataclasses import dataclass
from html import unescape
from urllib.parse import SplitResult, unquote, urlencode, urlsplit

from .types import Page

STACK_EXCHANGE_API = "https://api.stackexchange.com/2.3"
STACK_EXCHANGE_FILTER = "!FyMx1Jb1((()KCB8ELvTryVfizE_yOn2QOVSdA"
STACK_EXCHANGE_SITES = {
    "stackoverflow.com": "stackoverflow",
    "superuser.com": "superuser",
    "serverfault.com": "serverfault",
    "askubuntu.com": "askubuntu",
    "mathoverflow.net": "mathoverflow.net",
}
GITHUB_API = "https://api.github.com"
GITHUB_HOST = "github.com"
GITHUB_NAMES_WITHOUT_REPOSITORIES = frozenset(
    {
        "about",
        "account",
        "apps",
        "codespaces",
        "collections",
        "contact",
        "customer-stories",
        "enterprise",
        "events",
        "explore",
        "features",
        "issues",
        "login",
        "marketplace",
        "notifications",
        "organizations",
        "orgs",
        "pricing",
        "pulls",
        "search",
        "security",
        "sessions",
        "settings",
        "site",
        "solutions",
        "sponsors",
        "stars",
        "topics",
        "trending",
        "users",
    }
)
MAX_ANSWERS = 5
DEFAULT_PORTS = {"http": 80, "https": 443}
DOT_SEGMENTS = frozenset({".", ".."})
_STACK_EXCHANGE_HOST = re.compile(r"([a-z0-9-]+)\.stackexchange\.com")
_QUESTION_PATH = re.compile(
    r"/questions/(?P<long>\d{1,18})(?:/[^/]+(?:/(?P<answer>\d{1,18}))?)?/?"
    r"|/q/(?P<short>\d{1,18})(?:/\d+)?/?",
    re.ASCII,
)
_ANSWER_PATH = re.compile(r"/a/(\d{1,18})(?:/\d+)?/?", re.ASCII)
_ANSWER_FRAGMENT = re.compile(r"\d{1,18}", re.ASCII)
_REPOSITORY_PATH = re.compile(r"/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100})/?")


@dataclass(frozen=True)
class SiteAddress:
    requested_url: str
    url: str


@dataclass(frozen=True)
class _QuestionAddress(SiteAddress):
    named_answer: int | None


@dataclass(frozen=True)
class _AnswerAddress(SiteAddress):
    site: str
    answer_id: int


@dataclass(frozen=True)
class _ReadmeAddress(SiteAddress):
    repository: str


@dataclass(frozen=True)
class _Answer:
    answer_id: int
    score: int
    text: str


def site_address_for(url: str) -> SiteAddress | None:
    try:
        parts = urlsplit(url)
        host = _host_on_its_default_port(parts)
    except ValueError:
        return None
    if host is None or DOT_SEGMENTS & set(unquote(parts.path).split("/")):
        return None
    if host == GITHUB_HOST:
        return _readme_address(url, parts.path)
    site = _stack_exchange_site(host)
    return _question_or_answer_address(url, parts, site) if site is not None else None


def read_site_answer(address: SiteAddress, answer: object) -> SiteAddress | Page | None:
    match address:
        case _QuestionAddress():
            return _question_page(address, _first_item(answer))
        case _AnswerAddress():
            return _question_of_answer(address, _first_item(answer))
        case _ReadmeAddress():
            return _readme_page(address, answer)
    return None


def _host_on_its_default_port(parts: SplitResult) -> str | None:
    if parts.scheme not in DEFAULT_PORTS or "@" in parts.netloc or not parts.hostname:
        return None
    if parts.port not in (None, DEFAULT_PORTS[parts.scheme]):
        return None
    return parts.hostname.removeprefix("www.")


def _stack_exchange_site(host: str) -> str | None:
    community = _STACK_EXCHANGE_HOST.fullmatch(host)
    return community[1] if community else STACK_EXCHANGE_SITES.get(host)


def _question_or_answer_address(url: str, parts: SplitResult, site: str) -> SiteAddress | None:
    answer = _ANSWER_PATH.fullmatch(parts.path)
    if answer:
        answer_id = int(answer[1])
        return _AnswerAddress(
            url, _stack_exchange_url(f"answers/{answer_id}", site), site, answer_id
        )
    question = _QUESTION_PATH.fullmatch(parts.path)
    if not question:
        return None
    fragment = parts.fragment if _ANSWER_FRAGMENT.fullmatch(parts.fragment) else None
    named = question["answer"] or fragment
    return _question_address(
        url, site, int(question["long"] or question["short"]), int(named) if named else None
    )


def _question_address(
    url: str, site: str, question_id: int, named_answer: int | None
) -> _QuestionAddress:
    return _QuestionAddress(
        url, _stack_exchange_url(f"questions/{question_id}", site), named_answer
    )


def _stack_exchange_url(path: str, site: str) -> str:
    query = urlencode({"site": site, "filter": STACK_EXCHANGE_FILTER})
    return f"{STACK_EXCHANGE_API}/{path}?{query}"


def _readme_address(url: str, path: str) -> _ReadmeAddress | None:
    found = _REPOSITORY_PATH.fullmatch(path)
    if not found or found[1].casefold() in GITHUB_NAMES_WITHOUT_REPOSITORIES:
        return None
    repository = f"{found[1]}/{found[2]}"
    return _ReadmeAddress(url, f"{GITHUB_API}/repos/{repository}/readme", repository)


def _first_item(answer: object) -> dict[str, object]:
    items = answer.get("items") if isinstance(answer, dict) else None
    first = items[0] if isinstance(items, list) and items else None
    return first if isinstance(first, dict) else {}


def _question_of_answer(
    address: _AnswerAddress, item: dict[str, object]
) -> SiteAddress | None:
    question_id = _whole_number(item.get("question_id"))
    if question_id is None or question_id < 1:
        return None
    return _question_address(address.requested_url, address.site, question_id, address.answer_id)


def _question_page(address: _QuestionAddress, item: dict[str, object]) -> Page | None:
    title = _stack_exchange_text(item.get("title"))
    question = _stack_exchange_text(item.get("body_markdown"))
    entries = item.get("answers", [])
    if title is None or question is None or not isinstance(entries, list):
        return None
    accepted = item.get("accepted_answer_id")
    answers = sorted(
        (answer for answer in map(_read_answer, entries) if answer is not None),
        key=lambda answer: (
            answer.answer_id != address.named_answer,
            answer.answer_id != accepted,
            -answer.score,
        ),
    )
    sections = [f"# {title}", question]
    for answer in answers[:MAX_ANSWERS]:
        kind = "Accepted answer" if answer.answer_id == accepted else "Answer"
        sections += [f"## {kind} (score {answer.score})", answer.text]
    return _page(address, title, "\n\n".join(sections))


def _read_answer(entry: object) -> _Answer | None:
    if not isinstance(entry, dict):
        return None
    answer_id = _whole_number(entry.get("answer_id"))
    score = _whole_number(entry.get("score"))
    text = _stack_exchange_text(entry.get("body_markdown"))
    if answer_id is None or score is None or text is None:
        return None
    return _Answer(answer_id, score, text)


def _readme_page(address: _ReadmeAddress, answer: object) -> Page | None:
    content = answer.get("content") if isinstance(answer, dict) else None
    if not isinstance(content, str):
        return None
    try:
        text = b64decode("".join(content.split()), validate=True).decode("utf-8-sig")
    except ValueError:
        return None
    return _page(address, address.repository, text) if text.strip() else None


def _page(address: SiteAddress, title: str, text: str) -> Page:
    return Page(
        url=address.requested_url,
        title=title,
        markdown=text.replace("\r\n", "\n"),
        requested_url=address.requested_url,
        final_url=address.requested_url,
    )


def _stack_exchange_text(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return unescape(value).encode("utf-8", "replace").decode("utf-8").strip("\r\n")


def _whole_number(value: object) -> int | None:
    return value if type(value) is int else None
