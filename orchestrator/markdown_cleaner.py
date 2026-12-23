"""Generic HTML-to-Markdown extraction before semantic chunking."""
from collections import Counter
from collections.abc import Callable
from dataclasses import replace

from .page_html import PageHtml
from .types import CleanedPage, Page

Extractor = Callable[..., str | None]

SHORT_PAGE_CHARACTERS = 2_000
SMALLEST_SHARE_OF_RUNNING_TEXT = 0.25
SMALLEST_GAIN_OF_SECOND_ATTEMPT = 2


def _removed_line_count(original: str, cleaned: str) -> int:
    remaining = Counter(line.strip() for line in cleaned.splitlines() if line.strip())
    removed = 0
    for line in (line.strip() for line in original.splitlines() if line.strip()):
        if remaining[line]:
            remaining[line] -= 1
        else:
            removed += 1
    return removed


class MarkdownCleanerImpl:
    def __init__(
        self,
        extractor: Extractor,
        extractor_name: str,
        extractor_version: str,
        favor_recall: bool,
        include_comments: bool,
        include_tables: bool,
    ) -> None:
        self._extractor = extractor
        self._extractor_name = extractor_name
        self._extractor_version = extractor_version
        self._favor_recall = favor_recall
        self._include_comments = include_comments
        self._include_tables = include_tables

    @property
    def cleaner_version(self) -> str:
        return f"{self._extractor_name}@{self._extractor_version}"

    def _extract(self, html: str, url: str) -> str:
        extracted = self._extractor(
            html,
            url=url,
            output_format="markdown",
            favor_recall=self._favor_recall,
            include_comments=self._include_comments,
            include_tables=self._include_tables,
        )
        return (extracted or "").strip()

    def _main_text(self, source: str, url: str) -> str:
        page_html = PageHtml(source)
        text_file = page_html.text_file()
        if text_file is not None:
            return text_file
        text = self._extract(page_html.html(), url)
        repaired = page_html.html_with_lost_parts_unnamed(text)
        if repaired is not None:
            again = self._extract(repaired, url)
            if len(again) > len(text):
                text = again
        running_text = page_html.running_text_length()
        if (
            running_text < SHORT_PAGE_CHARACTERS
            or len(text) >= running_text * SMALLEST_SHARE_OF_RUNNING_TEXT
        ):
            return page_html.with_code(text)
        second = self._extract(page_html.html_as_one_article(), url)
        if len(second) > len(text) * SMALLEST_GAIN_OF_SECOND_ATTEMPT:
            text = second
        return page_html.with_code(text)

    def clean(self, page: Page) -> CleanedPage:
        original = page.original_markdown or page.markdown
        cleaned = ""
        if page.html:
            try:
                cleaned = self._main_text(page.html, page.url)
            except Exception:
                cleaned = ""
        cleaned = cleaned or page.markdown.strip()

        cleaned_page = replace(page, markdown=cleaned, original_markdown=original)
        return CleanedPage(
            page=cleaned_page,
            chars_before=len(page.markdown),
            chars_after=len(cleaned),
            blocks_dropped=_removed_line_count(original, cleaned),
            cleaner_version=self.cleaner_version,
        )
