from orchestrator.chunking.recursive_splitter import RecursiveCharacterTextSplitter
from orchestrator.text_tokens import count_tokens


def test_empty_or_whitespace_returns_empty():
    assert RecursiveCharacterTextSplitter().split_text("") == []
    assert RecursiveCharacterTextSplitter().split_text("   \n  ") == []


def test_paragraphs_become_separate_segments():
    splitter = RecursiveCharacterTextSplitter(chunk_size=5)
    out = splitter.split_text("alpha beta gamma\n\ndelta epsilon zeta")
    assert len(out) >= 2
    assert "".join(out).split() == "alpha beta gamma delta epsilon zeta".split()


def test_oversized_token_runs_force_split_by_size():
    splitter = RecursiveCharacterTextSplitter(chunk_size=3)
    out = splitter.split_text("one two three four five six seven eight")
    assert all(count_tokens(segment) <= 3 for segment in out)


def test_word_with_no_separators_is_preserved():
    splitter = RecursiveCharacterTextSplitter(chunk_size=2)
    out = splitter.split_text("x" * 50)
    assert out and "".join(out) == "x" * 50


def test_span_splitter_uses_contiguous_source_offsets_for_repeated_unicode_crlf_text():
    text = "Repeat e\u0301.\r\n\r\nRepeat e\u0301.\r\n\r\nFinal 東京."
    spans = RecursiveCharacterTextSplitter(chunk_size=2).split_text_with_spans(text)

    assert spans
    assert "".join(segment for segment, _, _ in spans) == text
    for segment, start, end in spans:
        assert segment == text[start:end]


def test_cjk_punctuation_splits_unspaced_sentences_naturally_with_exact_spans():
    text = (
        "第一句介绍东京的气候特征。"
        "第二句讨论京都的传统建筑！"
        "第三句提出有关轨道交通的问题？"
        "第四句列举细节；第五句补充说明，第六句总结。"
    )
    splitter = RecursiveCharacterTextSplitter(chunk_size=20)
    spans = splitter.split_text_with_spans(text)

    assert len(spans) >= 3
    assert "".join(segment for segment, _, _ in spans) == text
    for segment, start, end in spans:
        assert segment == text[start:end]
        assert count_tokens(segment) <= 20


def test_unspaced_cjk_without_punctuation_splits_into_bounded_exact_segments():
    text = "東京大阪京都札幌福岡神戸" * 10
    splitter = RecursiveCharacterTextSplitter(chunk_size=12)
    spans = splitter.split_text_with_spans(text)

    assert len(spans) == 10
    assert "".join(segment for segment, _, _ in spans) == text
    for segment, start, end in spans:
        assert segment == text[start:end]
        assert count_tokens(segment) <= 12
