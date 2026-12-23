import unicodedata

import pytest

from orchestrator.prefilter import CandidatePrefilterImpl, PREFILTER_STRATEGY
from orchestrator.types import Chunk


def _chunk(text, source_id, position=0, title="Title"):
    return Chunk(
        text=text,
        token_count=len(text.split()),
        source_url=f"https://{source_id}.test/article",
        title=title,
        position=position,
        source_id=source_id,
    )


def test_prefilter_keeps_relevant_chunks_and_limits_candidate_count():
    chunks = [
        _chunk("irrelevant filler", 1, 1),
        _chunk("oppenheimer born new york city", 1, 0),
        _chunk("another unrelated paragraph", 2, 1),
        _chunk("robert oppenheimer early life", 2, 0),
        _chunk("noise", 3, 0),
    ]

    result = CandidatePrefilterImpl(max_candidates=3).filter("Where was Oppenheimer born?", chunks)

    assert result.prefilter_strategy == PREFILTER_STRATEGY
    assert result.chunks_sent_to_reranker == 3
    assert result.chunks_prefiltered == 2
    assert any("born new york" in chunk.text for chunk in result.chunks)


def test_prefilter_preserves_at_least_one_chunk_per_source_when_possible():
    chunks = [
        _chunk("strong query match born oppenheimer new york", 1, 0),
        _chunk("another strong query match born oppenheimer", 1, 1),
        _chunk("weak but only source two", 2, 0),
        _chunk("weak but only source three", 3, 0),
    ]

    result = CandidatePrefilterImpl(max_candidates=3).filter("oppenheimer born", chunks)

    assert {chunk.source_id for chunk in result.chunks} == {1, 2, 3}


def test_prefilter_noops_when_chunk_count_is_under_limit():
    chunks = [_chunk("a", 1), _chunk("b", 2)]

    result = CandidatePrefilterImpl(max_candidates=5).filter("query", chunks)

    assert result.chunks == chunks
    assert result.chunks_prefiltered == 0
    assert result.chunks_sent_to_reranker == 2


@pytest.mark.parametrize(
    ("query", "matching_text", "matching_title", "unrelated_text"),
    [
        ("北京天气预报", "北京天气预报显示今日晴朗", "气象台", "上海地铁线路与换乘指南"),
        ("猫", "一只黑猫安静地坐在屋顶上", "故事集", "海边灯塔与潮汐变化记录"),
        ("がんばる", "毎日か\u3099んは\u3099る選手の記録", "スポーツ", "かんはる地域の観光案内"),
        ("ぱんだ", "は\u309aんた\u3099が竹を食べている", "動物園", "はんたの風景写真まとめ"),
        ("한국어 검색", unicodedata.normalize("NFD", "한국어 검색 품질 평가 문서"), "기술", "고대 로마 건축 양식 개요"),
        ("Москва погода", "Прогноз погоды Москва завтра ясно", "Погода", "История мореплавания и карт"),
        ("الذكاء الاصطناعي", "تطورات الذكاء الاصطناعي الحديثة", "تقنية", "تاريخ الملاحة البحرية القديمة"),
        ("café naïve España", "Un cafe naive en Espana por la tarde", "Viajes", "Mountain trail elevation notes"),
    ],
)
def test_prefilter_retains_multilingual_matching_chunk_above_fifty_candidates(
    query: str,
    matching_text: str,
    matching_title: str,
    unrelated_text: str,
):
    chunks = [
        _chunk(f"{unrelated_text} {index}", source_id=index + 1, position=0, title="Unrelated")
        for index in range(59)
    ]
    matching = _chunk(matching_text, source_id=60, position=0, title=matching_title)
    chunks.append(matching)

    result = CandidatePrefilterImpl().filter(query, chunks)

    assert result.chunks_sent_to_reranker == 50
    assert result.chunks_prefiltered == 10
    assert result.chunks[0] == matching


def test_prefilter_prefers_exact_cjk_bigram_over_scattered_characters_above_fifty():
    chunks = [
        _chunk(f"上海旅游指南第{index}段", source_id=index + 1, position=0, title="指南")
        for index in range(58)
    ]
    scattered = _chunk("北方南京路线介绍", source_id=59, position=0, title="路线")
    exact = _chunk("北京天气变化说明", source_id=60, position=0, title="天气")
    chunks.extend([scattered, exact])

    result = CandidatePrefilterImpl().filter("北京", chunks)

    assert result.chunks_sent_to_reranker == 50
    assert result.chunks_prefiltered == 10
    assert result.chunks[0] == exact
    assert result.chunks[1] == scattered


def test_prefilter_promotes_late_multilingual_chunk_within_same_source_above_fifty():
    chunks = [
        _chunk(f"unrelated filler paragraph {index}", source_id=1, position=index, title="Page")
        for index in range(59)
    ]
    matching = _chunk("東京の天気予報と気温", source_id=1, position=59, title="Page")
    chunks.append(matching)

    result = CandidatePrefilterImpl().filter("東京", chunks)

    assert result.chunks_sent_to_reranker == 50
    assert result.chunks_prefiltered == 10
    assert result.chunks[0] == matching
