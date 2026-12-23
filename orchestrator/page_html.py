"""HTML of a rendered page, prepared for the text extractor."""
import re
from collections.abc import Iterator
from copy import deepcopy
from string import whitespace
from uuid import uuid4

from lxml import etree
from lxml.html import HtmlElement, HTMLParser, document_fromstring

CODE_CONTROLS = frozenset({"button", "input", "nav", "script", "select", "style", "svg"})
CODE_ROWS = frozenset({"div", "li", "p", "tr"})
CODE_ROW_CLASS = re.compile(r"(?:^|[\s_-])(?:line|row)(?:\s|$)")
CODE_FRAMES = ("div", "code", "figure", "fieldset", "label")
INLINE_ELEMENTS = frozenset({"a", "b", "em", "i", "mark", "span", "strong"})
NAMES = ("class", "id")
STYLE_RULE_MARKS = frozenset("[](:")
ROW_BORDER = "\0"
BLANKS = f"{whitespace}{ROW_BORDER}\u00a0\u200b"
UNSELECTABLE = re.compile(r"user-select:\s*none")
STAND_IN = " the code of this block,"
LONGEST_STAND_IN = 1_000
QUOTE_AND_LIST_MARKS = " \t>-"
SHORTEST_FENCE = 3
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
_BLOCK_AROUND = etree.XPath("boolean(ancestor::pre)")
_TABLE_AROUND = etree.XPath("boolean(ancestor::table)")
_READER_COMMENTS = etree.XPath(
    ".//*[@id='comments' or @id='disqus_thread'"
    " or contains(concat(' ', normalize-space(@class), ' '), ' comments ')"
    " or contains(concat(' ', normalize-space(@class), ' '), ' comments-area ')"
    " or contains(concat(' ', normalize-space(@class), ' '), ' comment-list ')"
    " or contains(concat(' ', normalize-space(@class), ' '), ' commentlist ')]"
)


def _is_row(element: HtmlElement) -> bool:
    parent = element.getparent()
    if parent is not None and parent.tag in INLINE_ELEMENTS:
        return False
    return (
        element.tag in CODE_ROWS
        or "data-line" in element.attrib
        or CODE_ROW_CLASS.search(element.get("class", "")) is not None
    )


def _is_control(element: HtmlElement) -> bool:
    return (
        not isinstance(element.tag, str)
        or element.tag in CODE_CONTROLS
        or element.get("aria-hidden") == "true"
        or UNSELECTABLE.search(element.get("style", "")) is not None
    )


def _without_layout(text: str | None, beside_code: bool) -> str:
    if text and beside_code and text.isspace():
        return "\n" if "\n" in text else ""
    return text or ""


def _opening_text(element: HtmlElement) -> str:
    if element.tag == "br":
        return "\n"
    beside_code = element.tag == "pre" and element.find("code") is not None
    return f"{ROW_BORDER if _is_row(element) else ''}{_without_layout(element.text, beside_code)}"


def _closing_text(element: HtmlElement) -> str:
    ends_a_row = _is_row(element) and not _is_control(element)
    tail = _without_layout(element.tail, element.tag == "code")
    return f"{ROW_BORDER if ends_a_row else ''}{tail}"


def _code_pieces(block: HtmlElement) -> Iterator[str]:
    steps = etree.iterwalk(block, events=("start", "end"))
    for event, element in steps:
        if event == "end":
            if element is not block:
                yield _closing_text(element)
        elif element is not block and _is_control(element):
            steps.skip_subtree()
        else:
            yield _opening_text(element)


def _code_text(block: HtmlElement) -> str:
    text: list[str] = []
    for row in filter(None, "".join(_code_pieces(block)).split(ROW_BORDER)):
        if text and not text[-1].endswith("\n") and not row.startswith("\n"):
            text.append("\n")
        text.append(row)
    return "".join(text).strip("\n").rstrip()


def _language(block: HtmlElement) -> str:
    marked = [block, *block.iter("code")]
    for element in marked:
        language = element.get("data-language") or element.get("data-lang")
        if language:
            return language
    names = [name for element in marked for name in element.get("class", "").split()]
    named = next((name for name in names if name.startswith(("language-", "lang-"))), "")
    return named.partition("-")[2]


def _fenced(code: str, language: str) -> list[str]:
    longest = max((len(ticks) for ticks in re.findall(r"`+", code)), default=0)
    fence = "`" * max(SHORTEST_FENCE, longest + 1)
    word = language if re.fullmatch(r"[\w+#.-]+", language) else ""
    return [f"{fence}{word}", *code.split("\n"), fence]


def _forget_names(element: HtmlElement) -> None:
    for name in NAMES:
        element.attrib.pop(name, None)


def _texts_besides(element: HtmlElement, part: HtmlElement) -> Iterator[str]:
    yield element.text or ""
    for child in element:
        yield child.tail or ""
        if child is not part and not _is_control(child):
            yield from _code_pieces(child)


def _keep_only_plain_names(element: HtmlElement) -> None:
    names = element.get("class", "").split()
    plain = [name for name in names if STYLE_RULE_MARKS.isdisjoint(name)]
    if len(plain) < len(names):
        element.set("class", " ".join(plain))


def _has_text_besides(element: HtmlElement, part: HtmlElement) -> bool:
    return any(text.strip(BLANKS) for text in _texts_besides(element, part))


def _frame_of(block: HtmlElement) -> HtmlElement:
    frame = block
    for parent in block.iterancestors():
        if parent.tag not in CODE_FRAMES or _has_text_besides(parent, frame):
            return frame
        frame = parent
    return frame


def _stands_in_a_sentence(code: HtmlElement) -> bool:
    part = code
    beside_text = False
    for parent in code.iterancestors():
        beside_text = beside_text or _has_text_besides(parent, part)
        if parent.tag not in INLINE_ELEMENTS:
            return parent.tag == "p" and beside_text
        part = parent
    return False


def _stands_alone_in_a_box(code: HtmlElement) -> bool:
    box = next((parent for parent in code.iterancestors() if parent.tag not in INLINE_ELEMENTS), None)
    if box is None or box.tag != "div":
        return False
    return not "".join([box.text or "", *(child.tail or "" for child in box)]).strip()


def _write_on_one_line(code: HtmlElement) -> None:
    text = " ".join(code.text_content().split("\n"))
    names, tail = dict(code.attrib), code.tail
    code.clear()
    code.attrib.update(names)
    code.text, code.tail = text, tail


def _separate_blocks_from_inline_code(root: HtmlElement) -> None:
    for code in list(root.iter("code")):
        if _BLOCK_AROUND(code) or code.find(".//pre") is not None:
            continue
        has_lines = code.find(".//br") is not None or (
            "\n" in code.text_content().strip() and not _stands_in_a_sentence(code)
        )
        if has_lines and not _TABLE_AROUND(code):
            code.tag = "pre"
        elif not has_lines and not _stands_alone_in_a_box(code):
            _write_on_one_line(code)


class PageHtml:
    def __init__(self, source: str) -> None:
        parser = HTMLParser(encoding="utf-8", remove_comments=True, remove_pis=True)
        self._root = document_fromstring(source.encode("utf-8", "replace"), parser=parser)
        self._mark = f"codeblock{uuid4().hex}"
        self._place = re.compile(rf"{self._mark}(\d+)place(?:{STAND_IN}?)*")
        self._code_blocks: list[tuple[str, str]] = []
        self._frames: list[HtmlElement] = []
        self._simplify()
        for block in self._root.findall(".//pre"):
            self._put_mark(block)

    def _simplify(self) -> None:
        etree.strip_elements(self._root, "noscript", with_tail=False)
        for element in self._root.iter(etree.Element):
            _keep_only_plain_names(element)
            if element.get("data-as") == "p":
                element.tag = "p"
        _separate_blocks_from_inline_code(self._root)

    def _put_mark(self, block: HtmlElement) -> None:
        code = _code_text(block)
        language = _language(block)
        frame = _frame_of(block)
        tail = frame.tail
        frame.clear()
        frame.tail = tail
        frame.tag = "p"
        for ancestor in frame.iterancestors("figure", "fieldset", "label"):
            ancestor.tag = "div"
            _forget_names(ancestor)
        if code:
            size = min(len(code), LONGEST_STAND_IN) // len(STAND_IN)
            frame.text = f"{self._mark}{len(self._frames)}place{STAND_IN * size}"
            self._code_blocks.append((code, language))
            self._frames.append(frame)

    def text_file(self) -> str | None:
        if len(self._frames) != 1:
            return None
        body = self._frames[0].getparent()
        if body is None or body.tag != "body" or _has_text_besides(body, self._frames[0]):
            return None
        return self._code_blocks[0][0]

    def html(self) -> str:
        return etree.tostring(self._root, encoding="unicode", method="html")

    def html_with_lost_parts_unnamed(self, markdown: str) -> str | None:
        found = {int(position) for position in self._place.findall(markdown)}
        kept = {
            ancestor
            for position in found
            for ancestor in self._frames[position].iterancestors()
        }
        comments = set(_READER_COMMENTS(self._root))
        changed = False
        for position, frame in enumerate(self._frames):
            if position in found or not comments.isdisjoint(frame.iterancestors()):
                continue
            for ancestor in frame.iterancestors():
                if ancestor in kept:
                    break
                changed = changed or bool(set(NAMES) & set(ancestor.attrib))
                _forget_names(ancestor)
        return self.html() if changed else None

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

    def with_code(self, markdown: str) -> str:
        lines: list[str] = []
        block_ended = False
        for line in markdown.split("\n"):
            pieces = self._place.split(line)
            if len(pieces) == 1:
                if line.strip() or not block_ended:
                    lines.append(line)
                block_ended = False
            elif line.startswith("|"):
                lines.append(self._place.sub(self._code_in_a_cell, line))
            else:
                self._add_blocks(lines, pieces)
                block_ended = not lines[-1]
        return "\n".join(lines).rstrip()

    def _add_blocks(self, lines: list[str], pieces: list[str]) -> None:
        for position, piece in enumerate(pieces):
            if position % 2:
                if lines and lines[-1]:
                    lines.append("")
                lines.extend([*_fenced(*self._code_blocks[int(piece)]), ""])
            elif piece.strip(QUOTE_AND_LIST_MARKS):
                lines.append(piece.rstrip())

    def _code_in_a_cell(self, place: re.Match[str]) -> str:
        code = " ".join(self._code_blocks[int(place[1])][0].split()).replace("|", "\\|")
        return f"`{code}`"

    def _without_comments(self) -> HtmlElement:
        root = deepcopy(self._root)
        for comments in _READER_COMMENTS(root):
            if comments.getparent() is not None and comments.tag != "body":
                comments.drop_tree()
        return root
