import base64
import json
import re
from pathlib import Path

from orchestrator.tests.crawl4ai_stub import StubbedAnswer, StubbedCrawl4ai, json_answer

SAMPLES = Path(__file__).parent / "fixtures" / "site_api"

QUESTION_URL = "https://stackoverflow.com/questions/7001/why-does-my-tide-buffer-overflow"
SHORT_QUESTION_URL = "https://stackoverflow.com/q/7001"
ANSWER_URL = "https://stackoverflow.com/a/7104"
REPOSITORY_URL = "https://github.com/example-org/tidewatch"

QUESTION_API = "https://api.stackexchange.com/2.3/questions/7001"
ANSWER_API = "https://api.stackexchange.com/2.3/answers/7104"
README_API = "https://api.github.com/repos/example-org/tidewatch/readme"

READ_INSTEAD = {
    QUESTION_URL: [QUESTION_API],
    SHORT_QUESTION_URL: [QUESTION_API],
    ANSWER_URL: [ANSWER_API, QUESTION_API],
    REPOSITORY_URL: [README_API],
}

QUESTION_TITLE = 'Why does my "tide" buffer overflow when the gauge\'s reader pauses?'
QUESTION_TEXT = """\
I read a harbour gauge with a small script, and its buffer overflows:

    if level < 3 && ready:
        buffer.push("level")

The log then writes `&lt;full&gt;`. How do I keep the café's newest readings?"""
MOST_VOTED_ANSWER_TEXT = """\
Use a ring that forgets the oldest reading. It never grows:

    ring = Ring(size=64)
    while level < 3 && ready:
        ring.push("level")

The [gauge notes](https://gauges.test/notes?a=1&b=2) explain why."""
README_TEXT = """\
# Tidewatch

Tidewatch reads harbour gauges & keeps the newest levels.

<p align="center">A quiet tool. Grüße!</p>

    tidewatch read --level "< 3"

A full buffer is written as `&lt;full&gt;`."""

ACCEPTED, NAMED = 7102, 7104
BY_VOTES = (7103, 7105, 7107, 7101, 7102, 7106, 7104)

NOTHING_FOUND = {"items": [], "quota_remaining": 288}
STACK_EXCHANGE_LIMIT = {
    "error_id": 502,
    "error_message": "too many requests from this IP, more requests available in 4321 seconds",
    "error_name": "throttle_violation",
}
GITHUB_NOT_FOUND = {"message": "Not Found", "status": "404"}
GITHUB_LIMIT = {"message": "API rate limit exceeded"}


def stored(name: str) -> dict:
    return json.loads((SAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def stored_question(**changes: object) -> dict:
    answer = stored("stack-exchange-question")
    answer["items"][0].update(changes)
    return answer


def stored_answers() -> list[dict]:
    return stored_question()["items"][0]["answers"]


def readme_of(text: bytes, **changes: object) -> dict:
    encoded = base64.b64encode(text).decode("ascii")
    return {
        **stored("github-readme"),
        "size": len(text),
        "content": re.sub(r"(.{1,60})", r"\1\n", encoded),
        **changes,
    }


def answer_ids_in(markdown: str) -> list[int]:
    first_sentences = {
        answer["answer_id"]: answer["body_markdown"].partition(".")[0]
        for answer in stored_answers()
    }
    return [
        answer_id
        for _position, answer_id in sorted(
            (found.start(), answer_id)
            for answer_id, sentence in first_sentences.items()
            for found in re.finditer(re.escape(sentence), markdown)
        )
    ]


def stubbed_sites(
    answers: dict[str, StubbedAnswer] | None = None,
    seconds: dict[str, float] | None = None,
) -> StubbedCrawl4ai:
    return StubbedCrawl4ai(
        {
            QUESTION_API: json_answer(stored("stack-exchange-question")),
            ANSWER_API: json_answer(stored("stack-exchange-answer")),
            README_API: json_answer(stored("github-readme")),
            **(answers or {}),
        },
        seconds,
    )
