# URL selection
[Search](README.md) · [System specification](../README.md)

Which discovered URLs a search reads, and in which order. Read this page before you change the ranking, the per-domain limit or the URL diagnostics.

`SelectionPolicyImpl` in `orchestrator/selection.py` is a pure function of the candidates, the limits and the query. `_select_results` in `orchestrator/pipeline.py` calls it.

## Flow

1. `_safe_candidates` in `orchestrator/discovery_stage.py` drops every URL that the [URL safety](../url-safety/README.md) policy refuses. When the check itself fails, no candidate remains. A dropped URL counts in `stats.urls_discovered` and gets no URL diagnostic.
2. `domain_lists` builds the domain lists:
   - blocked: `DOMAIN_BLOCKLIST` and the request's `exclude_domains`;
   - allowed: the request's `domains`. With `ALLOWLIST_ONLY` it is `DOMAIN_ALLOWLIST`, or the entries that both lists hold when the request names `domains`. A request cannot widen the operator's list.
3. Each remaining candidate gets the reason `invalid_host`, `blocked_domain` or `outside_allowlist`, or goes on. A list entry matches its host and every subdomain.
4. Candidates are ordered by upstream score plus `0.25` times the lexical score. The lexical score is the share of the query's terms that occur in the title, snippet or URL. Ties go to the higher upstream score, then to the URL.
5. Three passes over that order fill at most `max_urls` places:

   | Pass | Takes a URL when | `selection_reason` |
   |---|---|---|
   | 1 | It brings an engine that no selected URL has | `engine_diversity` |
   | 2 | No selected URL has its host | `domain_diversity` |
   | 3 | A place is left | `score` |

6. Every other candidate gets the reason `domain_cap` when its host is full, or `rank_cap`.

The selected URLs go to Crawl4AI in the order of selection. That order also decides which copy of a duplicate page is [kept](cleaning-and-deduplication.md).

## Per-domain limit

Every pass respects the limit per host:

| Case | URLs per host |
|---|---|
| At most one allowed domain, or all candidates on one host | `max_urls` |
| `max_urls` is `1` or `2` | 1 |
| Any other case | `max_urls / 3` rounded up, at most 3 |

A host is the full host name, so `a.example.com` and `b.example.com` count separately.

## Diagnostics

`stats.url_diagnostics` holds one entry per decision: the URL, the scores, the engines and sub-queries that reported it, and the reason. The list has at most 50 entries and 65,536 bytes of JSON. Selected URLs come first, so the cut falls on filtered ones. `stats.url_diagnostics_omitted` counts the entries left out per reason.

## Limits

- [Response assembly](response-assembly.md#limits-of-a-request) states how `max_urls` is resolved.
- `lexical_terms` in `orchestrator/text_tokens.py` extracts the terms compared for the lexical score. It partitions raw text into CJK/Kana/Hangul runs (`\u4e00-\u9fff`, `\u3400-\u4dbf`, `\uf900-\ufaff`, `\u3040-\u309f` including combining voiced and semi-voiced kana marks `\u3099` and `\u309a`, `\u30a0-\u30ff`, `\u31f0-\u31ff`, `\uac00-\ud7af`, `\u1100-\u11ff`, `\uff66-\uff9f`) and non-CJK runs before normalization. Non-CJK runs undergo NFKD normalization, nonspacing combining-mark (`Mn`) stripping, and `casefold()`, keeping Unicode alphanumeric runs of at least two characters. CJK/Kana/Hangul runs undergo NFC normalization and `casefold()`, keeping Hangul syllables and voiced or semi-voiced kana intact, and emit every single alphanumeric character and every overlapping two-character bigram inside each alphanumeric segment. A query that yields no terms has a lexical score of `0`, and the upstream score alone orders its candidates.
- With `ALLOWLIST_ONLY`, `domains` and `DOMAIN_ALLOWLIST` are compared as written. A subdomain of an allowed domain, or the same domain in another case, leaves no allowed domain and selects nothing.

## Decision

- [The URL count is capped before crawling](../../adr/0110-the-url-count-is-capped-before-crawling.md)
- [URL ranking adds a quarter of the lexical score](../../adr/0113-url-ranking-adds-a-quarter-of-the-lexical-score.md)
- [Selection favors different engines and domains](../../adr/0114-selection-favors-different-engines-and-domains.md)
- [URL diagnostics keep selected URLs first](../../adr/0129-url-diagnostics-keep-selected-urls-first.md)
