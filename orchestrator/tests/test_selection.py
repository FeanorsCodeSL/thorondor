import unicodedata

import pytest

from orchestrator.selection import SelectionPolicyImpl
from orchestrator.types import DiscoveryResult


def _r(url, score):
    return DiscoveryResult(url, url, "", "e", score)


def _result(title, url, snippet, engine, score):
    return DiscoveryResult(title, url, snippet, engine, score)


def test_blocklist_allowlist_cap_and_stable_order():
    results = [
        _r("https://b.test/x", 0.8),
        _r("https://a.test/x", 0.8),
        _r("https://blocked.test/x", 0.9),
        _r("https://c.test/x", 0.7),
    ]
    out = SelectionPolicyImpl().select(results, 2, {"blocked.test"}, {"a.test", "b.test", "c.test"})
    assert [r.url for r in out] == ["https://a.test/x", "https://b.test/x"]


def test_allowlist_keeps_only_matching_hosts():
    out = SelectionPolicyImpl().select(
        [_r("https://a.test/x", 0.9), _r("https://b.test/x", 0.8)],
        10,
        set(),
        {"b.test"},
    )
    assert [r.url for r in out] == ["https://b.test/x"]


def test_blocklist_matches_canonical_host_suffixes():
    out = SelectionPolicyImpl().select(
        [
            _r("https://EVIL.COM./x", 1.0),
            _r("https://sub.evil.com/x", 0.9),
            _r("https://safe.com/x", 0.8),
        ],
        10,
        {"evil.com"},
    )

    assert [r.url for r in out] == ["https://safe.com/x"]


def test_allowlist_matches_canonical_host_suffixes():
    out = SelectionPolicyImpl().select(
        [
            _r("https://sub.example.com/x", 1.0),
            _r("https://other.com/x", 0.9),
        ],
        10,
        set(),
        {"example.com."},
    )

    assert [r.url for r in out] == ["https://sub.example.com/x"]


def test_selection_applies_per_domain_cap_before_filling_rank_cap():
    results = [
        _r("https://same.test/a", 1.0),
        _r("https://same.test/b", 0.99),
        _r("https://same.test/c", 0.98),
        _r("https://other.test/a", 0.5),
        _r("https://third.test/a", 0.4),
    ]

    out = SelectionPolicyImpl().select(results, 4, set())

    assert [r.url for r in out] == [
        "https://same.test/a",
        "https://other.test/a",
        "https://third.test/a",
        "https://same.test/b",
    ]


def test_selection_preserves_engine_diversity_before_score_fill():
    results = [
        _result("A", "https://a.test/x", "", "engine-a", 1.0),
        _result("B", "https://b.test/x", "", "engine-a", 0.99),
        _result("C", "https://c.test/x", "", "engine-b", 0.7),
    ]

    out = SelectionPolicyImpl().select(results, 2, set())

    assert [r.url for r in out] == ["https://a.test/x", "https://c.test/x"]


def test_selection_uses_lexical_query_signal_as_tie_breaker():
    results = [
        _result("Unrelated", "https://b.test/x", "nothing about the question", "e", 0.8),
        _result("J Robert Oppenheimer", "https://a.test/x", "born in New York City", "e", 0.8),
    ]

    out = SelectionPolicyImpl().select(results, 2, set(), query="Where was Oppenheimer born?")

    assert [r.url for r in out] == ["https://a.test/x", "https://b.test/x"]


def test_selection_diagnostics_report_selected_and_filtered_reasons():
    selected, diagnostics = SelectionPolicyImpl().select_with_diagnostics(
        [
            _r("https://blocked.test/x", 1.0),
            _r("https://same.test/a", 0.9),
            _r("https://same.test/b", 0.8),
            _r("https://same.test/c", 0.7),
        ],
        2,
        {"blocked.test"},
    )

    assert [r.url for r in selected] == ["https://same.test/a", "https://same.test/b"]
    reasons = {item.result.url: item.filtered_reason or item.selection_reason for item in diagnostics}
    assert reasons["https://blocked.test/x"] == "blocked_domain"
    assert reasons["https://same.test/a"] == "engine_diversity"
    assert reasons["https://same.test/c"] == "domain_cap"


def test_selection_diagnostics_keep_all_decisions_and_selected_lexical_scores():
    blocked = [_r(f"https://blocked.test/{index}", 1.0) for index in range(60)]
    selected, diagnostics = SelectionPolicyImpl().select_with_diagnostics(
        blocked + [_result("Oppenheimer", "https://answer.test/x", "born in New York", "e", 0.8)],
        1,
        {"blocked.test"},
        query="Where was Oppenheimer born?",
    )

    assert [item.url for item in selected] == ["https://answer.test/x"]
    assert len(diagnostics) == 61
    selected_decision = next(item for item in diagnostics if item.selected)
    assert selected_decision.lexical_score > 0


@pytest.mark.parametrize(
    ("query", "matching_title", "matching_snippet", "unrelated_title", "unrelated_snippet"),
    [
        ("北京天气预报", "北京天气预报", "今日晴朗微风", "上海交通指南", "地铁线路介绍"),
        ("猫", "都市里的黑猫故事", "夜色中的猫咪", "都市里的海鸥故事", "海边风景介绍"),
        ("がんばる", "か\u3099んは\u3099る日記", "毎日の練習", "かんはる日記", "別の記録"),
        ("は\u309aんた\u3099", "ぱんだ観察記録", "竹を食べる姿", "はんた記録", "別の内容"),
        ("한국어 검색", unicodedata.normalize("NFD", "한국어 검색 안내"), "정확한 결과", "영국 역사 안내", "고대 유적"),
        ("Москва погода", "Погода в Москве", "Москва прогноз на неделю", "Новости спорта", "Футбольный матч"),
        ("الذكاء الاصطناعي", "مقدمة في الذكاء الاصطناعي", "تطبيقات حديثة", "تاريخ الملاحة البحرية", "سفن قديمة"),
        ("café naïve España", "Cafe Naive Espana Guide", "Travel notes", "Mountain Hiking Guide", "Trail map"),
    ],
)
def test_selection_ranks_multilingual_matching_url_above_equal_score_unrelated(
    query: str,
    matching_title: str,
    matching_snippet: str,
    unrelated_title: str,
    unrelated_snippet: str,
):
    results = [
        _result(unrelated_title, "https://a-unrelated.test/x", unrelated_snippet, "e", 0.8),
        _result(matching_title, "https://z-match.test/x", matching_snippet, "e", 0.8),
    ]

    selected, diagnostics = SelectionPolicyImpl().select_with_diagnostics(
        results,
        2,
        set(),
        query=query,
    )

    assert [item.url for item in selected] == ["https://z-match.test/x", "https://a-unrelated.test/x"]
    scores_by_url = {item.result.url: item.lexical_score for item in diagnostics}
    assert scores_by_url["https://z-match.test/x"] > scores_by_url["https://a-unrelated.test/x"]
    assert scores_by_url["https://z-match.test/x"] > 0.0


def test_selection_prefers_exact_cjk_bigram_over_scattered_characters():
    results = [
        _result("北方南京指南", "https://a-scattered.test/x", "旅游路线", "e", 0.8),
        _result("北京天气指南", "https://z-exact.test/x", "今日预报", "e", 0.8),
    ]

    selected, diagnostics = SelectionPolicyImpl().select_with_diagnostics(
        results,
        2,
        set(),
        query="北京",
    )

    assert [item.url for item in selected] == ["https://z-exact.test/x", "https://a-scattered.test/x"]
    scores_by_url = {item.result.url: item.lexical_score for item in diagnostics}
    assert scores_by_url["https://z-exact.test/x"] > scores_by_url["https://a-scattered.test/x"] > 0.0
