import re
import unicodedata

import pytest

from orchestrator.text_tokens import (
    count_tokens,
    count_whitespace_tokens,
    iter_token_spans,
    lexical_terms,
)


@pytest.mark.parametrize(
    "text",
    [
        "hello world, this is a plain ASCII sentence.",
        "café naïve España Straße İstanbul — v2.0",
        "Москва и Киев: новости 2026 года!",
        "الذكاء الاصطناعي في القاهرة 2026",
        "  leading\tand\nmultiple   spaces\u00a0here  ",
    ],
)
def test_iter_token_spans_matches_non_whitespace_regex_on_non_cjk_text(text: str):
    expected_spans = [(match.start(), match.end()) for match in re.finditer(r"\S+", text)]

    spans = list(iter_token_spans(text))

    assert spans == expected_spans
    assert count_tokens(text) == len(expected_spans)
    assert count_tokens(text) == count_whitespace_tokens(text)
    assert [text[start:end] for start, end in spans] == re.findall(r"\S+", text)


@pytest.mark.parametrize(
    ("text", "expected_tokens"),
    [
        ("东京天气", ["东", "京", "天", "气"]),
        ("\u3400\uf900", ["\u3400", "\uf900"]),
        ("がんばる", ["が", "ん", "ば", "る"]),
        ("テスト\u31f0", ["テ", "ス", "ト", "\u31f0"]),
        ("한국어", ["한", "국", "어"]),
        ("\u1100\u1161", ["\u1100", "\u1161"]),
        ("ｶﾀｶﾅ", ["ｶ", "ﾀ", "ｶ", "ﾅ"]),
    ],
)
def test_iter_token_spans_emits_single_codepoint_spans_for_cjk_kana_and_hangul(
    text: str,
    expected_tokens: list[str],
):
    spans = list(iter_token_spans(text))

    assert [text[start:end] for start, end in spans] == expected_tokens
    assert all(end - start == 1 for start, end in spans)
    assert count_tokens(text) == len(expected_tokens)


def test_iter_token_spans_splits_mixed_latin_and_cjk_preserving_exact_offsets():
    text = "  Python3東京テスト123\u3000café한국어! "

    spans = list(iter_token_spans(text))
    slices = [text[start:end] for start, end in spans]

    assert slices == ["Python3", "東", "京", "テ", "ス", "ト", "123", "café", "한", "국", "어", "!"]
    assert count_tokens(text) == len(slices)
    assert count_whitespace_tokens(text) == 2


@pytest.mark.parametrize("text", ["", " ", "   \t\n\r\u00a0\u3000"])
def test_empty_and_whitespace_text_produces_zero_tokens_and_no_terms(text: str):
    assert list(iter_token_spans(text)) == []
    assert count_tokens(text) == 0
    assert count_whitespace_tokens(text) == 0
    assert lexical_terms(text) == set()


def test_lexical_terms_emits_cjk_unigrams_and_bigrams():
    terms = lexical_terms("北京天气")

    assert terms == {"北", "京", "天", "气", "北京", "京天", "天气"}
    assert lexical_terms("京") <= terms


def test_lexical_terms_prefers_exact_cjk_bigram_over_scattered_characters():
    query = lexical_terms("北京")
    exact_match = lexical_terms("北京天气预报")
    scattered_match = lexical_terms("北方南京预报")
    unrelated = lexical_terms("上海天气预报")

    exact_overlap = len(query & exact_match) / len(query)
    scattered_overlap = len(query & scattered_match) / len(query)
    unrelated_overlap = len(query & unrelated) / len(query)

    assert exact_overlap > scattered_overlap > unrelated_overlap == 0.0


def test_lexical_terms_preserves_japanese_voiced_kana_in_nfc_and_nfd():
    nfc_voiced = lexical_terms("がんばる")
    nfd_voiced = lexical_terms("か\u3099んは\u3099る")
    nfc_semivoiced = lexical_terms("ぱんだ")
    nfd_semivoiced = lexical_terms("は\u309aんた\u3099")

    assert nfc_voiced == nfd_voiced == {"が", "ん", "ば", "る", "がん", "んば", "ばる"}
    assert nfc_semivoiced == nfd_semivoiced == {"ぱ", "ん", "だ", "ぱん", "んだ"}
    assert lexical_terms("が") != lexical_terms("か")
    assert lexical_terms("ぱ") != lexical_terms("は")
    assert lexical_terms("ぱ") != lexical_terms("ば")


def test_lexical_terms_handles_kana_punctuation_and_prolonged_sound_mark():
    assert lexical_terms("東京・大阪") == {"東", "京", "東京", "大", "阪", "大阪"}
    assert lexical_terms("ラーメン") == {"ラ", "ー", "メ", "ン", "ラー", "ーメ", "メン"}


def test_lexical_terms_matches_composed_and_nfd_decomposed_korean_hangul():
    composed = lexical_terms("한국어")
    decomposed = lexical_terms(unicodedata.normalize("NFD", "한국어"))

    assert composed == decomposed == {"한", "국", "어", "한국", "국어"}


def test_lexical_terms_normalizes_cyrillic_arabic_and_accented_latin():
    assert lexical_terms("Москва и ёлка") == {"москва", "елка"}
    assert lexical_terms("الذكاء الاصطناعي في القاهرة") == {"الذكاء", "الاصطناعي", "في", "القاهرة"}
    assert lexical_terms("مَرْحَبًا الإسلام") == lexical_terms("مرحبا الاسلام")
    assert lexical_terms("café naïve España Straße") == {"cafe", "naive", "espana", "strasse"}
    assert lexical_terms("cafe\u0301 Espan\u0303a") == {"cafe", "espana"}
    assert lexical_terms("a 1 é !@#$ \u3099 \u309b") == set()


def test_lexical_terms_partitions_mixed_latin_and_cjk_before_normalization():
    terms = lexical_terms("café東京か\u3099んばる2026")

    assert "cafe" in terms
    assert "2026" in terms
    assert {"東", "京", "東京", "が", "ん", "ば", "る", "がん"} <= terms
    assert "か" not in terms
