"""HTML of a rendered page, simplified for the text extractor."""
from collections.abc import Iterator
from copy import deepcopy

from lxml import etree
from lxml.html import HtmlElement, HTMLParser, document_fromstring

CODE_CONTROLS = frozenset({"button", "input", "nav", "script", "select", "style", "svg"})
CODE_ROWS = frozenset({"div", "li", "p", "tr"})
CODE_FRAMES = ("figure", "fieldset", "label")
NAMES = ("class", "id")
ROW_BORDER = "\0"
BESIDES_THE_TEXT = (
    "a",
    "aside",
    "button",
    "dialog",
    "footer",
    "form",
    "head",
    "header",
    "iframe",
    "nav",
    "script",
    "select",
    "style",
    "svg",
    "template",
)
_HOLDS_MORE_THAN_ONE_CODE_BLOCK = etree.XPath(
    "count(.//pre) > 1 or .//p or .//ul or .//ol or .//table or .//section or .//article"
    " or .//h1 or .//h2 or .//h3 or .//h4 or .//h5 or .//h6"
)
_READER_COMMENTS = etree.XPath(
    ".//*[@id='comments' or @id='disqus_thread'"
    " or contains(concat(' ', normalize-space(@class), ' '), ' comments ')"
    " or contains(concat(' ', normalize-space(@class), ' '), ' comments-area ')"
    " or contains(concat(' ', normalize-space(@class), ' '), ' comment-list ')"
    " or contains(concat(' ', normalize-space(@class), ' '), ' commentlist ')]"
)


def _is_row(element: HtmlElement) -> bool:
    return element.tag in CODE_ROWS


def _is_control(element: HtmlElement) -> bool:
    return (
        not isinstance(element.tag, str)
        or element.tag in CODE_CONTROLS
        or element.get("aria-hidden") == "true"
    )


def _opening_text(element: HtmlElement) -> str:
    if element.tag == "br":
        return "\n"
    return f"{ROW_BORDER if _is_row(element) else ''}{element.text or ''}"


def _closing_text(element: HtmlElement) -> str:
    ends_a_row = _is_row(element) and not _is_control(element)
    return f"{ROW_BORDER if ends_a_row else ''}{element.tail or ''}"


def _code_pieces(block: HtmlElement) -> Iterator[str]:
    steps = etree.iterwalk(block, events=("start", "end"))
    for event, element in steps:
        if event == "end":
            if element is not block:
                yield _closing_text(element)
        elif _is_control(element):
            steps.skip_subtree()
        else:
            yield _opening_text(element)


def _code_text(block: HtmlElement) -> str:
    text: list[str] = []
    for row in filter(None, "".join(_code_pieces(block)).split(ROW_BORDER)):
        if text and not text[-1].endswith("\n") and not row.startswith("\n"):
            text.append("\n")
        text.append(row)
    return "".join(text).strip("\n")


def _language_class(block: HtmlElement) -> str | None:
    marked = [block, *block.iter("code")]
    for element in marked:
        language = element.get("data-language")
        if language:
            return f"language-{language}"
    names = [name for element in marked for name in element.get("class", "").split()]
    return next((name for name in names if name.startswith(("language-", "lang-"))), None)


def _forget_names(element: HtmlElement) -> None:
    for name in NAMES:
        element.attrib.pop(name, None)


def _open_frames(block: HtmlElement) -> None:
    for frame in block.iterancestors(*CODE_FRAMES):
        frame.tag = "div"
        _forget_names(frame)
    wrapper = block.getparent()
    if wrapper is not None and wrapper.tag == "div" and not _HOLDS_MORE_THAN_ONE_CODE_BLOCK(wrapper):
        _forget_names(wrapper)


def _is_in_table_cell(block: HtmlElement) -> bool:
    return next(block.iterancestors("td", "th"), None) is not None


def _simplify_code_block(block: HtmlElement) -> None:
    text = _code_text(block)
    language = _language_class(block)
    tail = block.tail
    block.clear()
    block.tail = tail
    code = etree.SubElement(block, "code")
    code.text = text if _is_in_table_cell(block) else f"{text}\n"
    if language is not None:
        code.set("class", language)
    _open_frames(block)


class PageHtml:
    def __init__(self, source: str) -> None:
        parser = HTMLParser(encoding="utf-8", remove_comments=True, remove_pis=True)
        self._root = document_fromstring(source.encode("utf-8", "replace"), parser=parser)
        etree.strip_elements(self._root, "noscript", with_tail=False)
        for block in self._root.findall(".//pre"):
            _simplify_code_block(block)

    def html(self) -> str:
        return etree.tostring(self._root, encoding="unicode", method="html")

    def html_as_one_article(self) -> str:
        root = self._without_comments()
        for element in root.iter(etree.Element):
            _forget_names(element)
        for body in root.findall("body"):
            body.tag = "article"
        return etree.tostring(root, encoding="unicode", method="html")

    def running_text_length(self) -> int:
        root = self._without_comments()
        etree.strip_elements(root, *BESIDES_THE_TEXT, with_tail=False)
        return sum(len(text.strip()) for text in root.itertext())

    def _without_comments(self) -> HtmlElement:
        root = deepcopy(self._root)
        for comments in _READER_COMMENTS(root):
            if comments.getparent() is not None and comments.tag != "body":
                comments.drop_tree()
        return root
