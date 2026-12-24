# Passage selection and reranking
[Search](README.md) · [System specification](../README.md)

Which chunks of the read pages survive, and in which order. Read this page before you change the pre-filter, the reranker client, the relevance floor or the evidence-quality gate.

`_scored_evidence` in `orchestrator/pipeline.py` runs the steps in this order. Every step judges chunks against the caller's query.

## Flow

1. **Pre-filter.** `CandidatePrefilterImpl` in `orchestrator/prefilter.py` lets every chunk through when there are at most 50. Above 50 it scores each chunk with words only, keeps the best chunk of each page, and fills the rest by score. `stats.chunks_prefiltered` counts the dropped chunks and `stats.chunks_sent_to_reranker` the kept ones.
2. **Reranker.** `RerankerClient` in `orchestrator/clients/reranker_client.py` posts `query`, `documents` and `model` to `{RERANKER_ENDPOINT}{RERANKER_PATH}`, one batch of `RERANKER_BATCH_SIZE` chunks after another. `RERANKER_STAGE_TIMEOUT_S` is the authoritative monotonic deadline for all batches together, and `RERANKER_TIMEOUT_S` caps each batch request; each batch runs under the shorter of `RERANKER_TIMEOUT_S` and the remaining stage time, and no further batch starts once the stage deadline expires. `orchestrator/pipeline.py` leaves the stage deadline to `RerankerClient` (`enforces_stage_deadline = True`) and applies an outer timeout only for custom reranker implementations without that attribute.
3. **Relevance floor.** `_apply_relevance_floor` keeps the chunks whose score is greater than `RELEVANCE_SCORE_FLOOR`. `stats.passages_dropped_below_threshold` counts the rest, and `stats.relevance_threshold_policy` shows the rule, for example `score>0.0`.
4. **Evidence-quality gate.** With `EVIDENCE_QUALITY_ENABLED` `true`, `filter_evidence_quality` in `orchestrator/evidence_quality.py` drops boilerplate.
5. The survivors go to [response assembly](response-assembly.md), ordered by score.

## Pre-filter score

The score is the share of the query's terms in the chunk's text, plus `0.35` times their share in the page title, plus a small bonus for an early position. `stats.prefilter_strategy` is `lexical-source-preserving@1`. Both the query and each chunk are tokenized with `lexical_terms` in `orchestrator/text_tokens.py`, following the rules in [URL selection](url-selection.md#limits); without a term, the position in the page decides.

## Reranker answers

- The client reads the list `results` or `data`. An item names its chunk with an integer `index`, or by its place in the list, and its score with `score`, `relevance_score` or `rank_score`.
- Every item must carry a finite non-boolean numeric score (`int` or `float`, excluding `bool`, `null`, strings, `NaN`, `Infinity` and `-Infinity`). Score validation runs on every item before any out-of-range or repeated index is skipped; any item with a missing or invalid score rejects the entire batch.
- An index outside the batch or a repeated index on an otherwise valid item is ignored.
- A batch that times out, fails or gives no usable score is counted in `stats.reranker_batches_failed` and writes a `reranker_batch_failed` warning ([Logging and request IDs](../agent-interface/logging-and-request-ids.md#event-reranker_batch_failed)). Batches that finish before `RERANKER_STAGE_TIMEOUT_S` stay, and external caller cancellation propagates immediately without waiting.
- A chunk without a score gets the lowest received score minus `1.0`, and `stats.reranker_floor_filled` is `true`. The relevance floor applies to it as to any other chunk.

`score_components` of a passage names where its score comes from:

| `name` | `strategy` | Meaning |
|---|---|---|
| `reranker` | `external-reranker@1` | The model's score |
| `reranker_floor` | `reranker-partial-floor@1` | The filled score of a chunk the reranker did not score |
| `position_fallback` | `position-fallback@1` | The order before reranking, when the [reranker is down](degraded-modes.md#reranker) |

## Evidence-quality rules

`stats.evidence_quality_strategy` is `evidence-quality@1`, and `stats.evidence_quality_drops` counts the dropped chunks per rule:

| Rule | Drops a chunk when |
|---|---|
| `navigation_boilerplate` | It has at most 300 characters and three lines or more, and at least three lines and 60% of the lines are menu words such as `home` or `sign in` |
| `footer_boilerplate` | It has at most 500 characters and three lines or more, at least two lines hold footer phrases such as `privacy policy`, and its lines are shorter than 60 characters on average |
| `link_dominated` | It has at least six Markdown links, fewer than 120 characters once each link is reduced to its label, and at least 80% of the labels are generic, such as `read more` |

## Limits

- The floor is strict: with `RELEVANCE_SCORE_FLOOR` `0.0`, a score of `0` or less is dropped, so `0.0` does not switch the floor off. The scale of the scores is the model's own.
- The floor does not apply to the position fallback.
- A search returns fewer passages, or none, rather than filling the answer with chunks below the floor.
- The pre-filter keeps one chunk per page as long as there are at most 50 pages; a search reads at most 20.

## Decision

- [At most 50 chunks reach the reranker](../../adr/0118-at-most-50-chunks-reach-the-reranker.md)
- [The pre-filter scores words and keeps every page](../../adr/0119-the-pre-filter-scores-words-and-keeps-every-page.md)
- [Relevance is judged against the original query](../../adr/0120-relevance-is-judged-against-the-original-query.md)
- [Chunks without a score get a floor score](../../adr/0121-chunks-without-a-score-get-a-floor-score.md)
- [The relevance floor is strict and applies only to reranked scores](../../adr/0126-the-relevance-floor-is-strict.md)
- [The evidence-quality gate is off by default](../../adr/0127-the-evidence-quality-gate-is-off-by-default.md)
