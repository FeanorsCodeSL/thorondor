import re
import unicodedata
from collections.abc import Iterator

_CJK_CODEPOINTS = (
    "\u4e00-\u9fff"
    "\u3400-\u4dbf"
    "\uf900-\ufaff"
    "\u3040-\u309f"
    "\u30a0-\u30ff"
    "\u31f0-\u31ff"
    "\uac00-\ud7af"
    "\u1100-\u11ff"
    "\uff66-\uff9f"
)
_KANA_COMBINING_MARKS = "\u3099\u309a"
_CJK_LEXICAL_CODEPOINTS = _CJK_CODEPOINTS + _KANA_COMBINING_MARKS

_TOKEN_SPAN_RE = re.compile(rf"[{_CJK_CODEPOINTS}]|[^\s{_CJK_CODEPOINTS}]+")
_SCRIPT_RUN_RE = re.compile(
    rf"(?P<cjk>[{_CJK_LEXICAL_CODEPOINTS}]+)|(?P<other>[^{_CJK_LEXICAL_CODEPOINTS}]+)"
)
_ALNUM_RUN_RE = re.compile(r"[^\W_]+")


def iter_token_spans(text: str) -> Iterator[tuple[int, int]]:
    for match in _TOKEN_SPAN_RE.finditer(text):
        yield match.start(), match.end()


def count_tokens(text: str) -> int:
    return sum(1 for _ in _TOKEN_SPAN_RE.finditer(text))


def count_whitespace_tokens(text: str) -> int:
    return len(text.split())


def _normalize_non_cjk(run: str) -> str:
    decomposed = unicodedata.normalize("NFKD", run)
    stripped = "".join(
        character
        for character in decomposed
        if unicodedata.category(character) != "Mn"
    )
    return stripped.casefold()


def _cjk_terms(run: str) -> Iterator[str]:
    normalized = unicodedata.normalize("NFC", run).casefold()
    for segment in _ALNUM_RUN_RE.findall(normalized):
        for index, character in enumerate(segment):
            yield character
            if index + 1 < len(segment):
                yield segment[index : index + 2]


def _non_cjk_terms(run: str) -> Iterator[str]:
    normalized = _normalize_non_cjk(run)
    for token in _ALNUM_RUN_RE.findall(normalized):
        if len(token) > 1:
            yield token


def lexical_terms(text: str) -> set[str]:
    terms: set[str] = set()
    for match in _SCRIPT_RUN_RE.finditer(text):
        cjk_run = match.group("cjk")
        if cjk_run is not None:
            terms.update(_cjk_terms(cjk_run))
        else:
            terms.update(_non_cjk_terms(match.group("other")))
    return terms
