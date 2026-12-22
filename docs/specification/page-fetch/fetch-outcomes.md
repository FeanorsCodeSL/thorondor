# Fetch outcomes
[Page fetch](README.md) · [System specification](../README.md)

What each outcome of a fetched URL means, when it occurs and whether a caller may retry it. Read this page before you add, rename or reorder an outcome, or change what counts as content. The fields of a result are listed by the [Agent interface](../agent-interface/README.md).

`run_fetch` in `orchestrator/fetch_pipeline.py` returns one result per requested URL, in request order. The outcome is a member of `FetchOutcomeCode` in `orchestrator/outcome_codes.py`. A failed URL is a result with its own outcome; it never fails the other URLs of the request. `retryable` is `true` for the members of `RETRYABLE_FETCH_OUTCOMES`, and Thorondor itself does not retry a fetch.

## Outcomes

| Outcome | Occurs when | Retryable |
|---|---|---|
| `content` | The page has text after cleaning | no |
| `unsafe_target` | The URL check refuses the requested URL, or raises an error; nothing is sent to Crawl4AI | no |
| `unsafe_redirect` | The final URL differs from the requested one and the URL check refuses it | no |
| `unsupported_capability` | The extractor lacks a requested [capability](capabilities-and-content-limits.md), or the page is a PDF or a document and the request did not ask for `pdf` or `document` | no |
| `unsupported_content` | The content type is neither text, XML, JSON, PDF nor one of the four document types | no |
| `robots_refused` | Crawl4AI marks the page or its metadata with `robots_denied: true` | no |
| `challenge` | The page looks like a bot check | no |
| `empty_shell` | The page has no Markdown, its HTML holds a `<script` tag, and fewer than 32 characters of text remain without scripts, styles and tags | no |
| `extraction_empty` | The page has no Markdown and is not an empty shell, or cleaning leaves no text | no |
| `content_too_large` | The page or the Crawl4AI answer exceeds its [byte limit](capabilities-and-content-limits.md#limits) | no |
| `malformed_upstream_response` | The Crawl4AI answer is not JSON or holds no page, or the final URL is over 8,192 bytes or not valid UTF-8 | no |
| `local_processing_failure` | Reading the answer or cleaning the page raises an error in the orchestrator | no |
| `rate_limited` | The target site or the Crawl4AI API answers `429` | yes |
| `upstream_timeout` | Crawl4AI does not answer within the [batch deadline](crawl4ai-client.md) | yes |
| `upstream_failure` | The connection to Crawl4AI fails, its API answers with a status other than `200` and `429`, it reports `success: false`, or it returns nothing for the URL | yes |
| `capacity_unavailable` | No [crawl slot](crawl4ai-client.md#limits) becomes free in time | yes |
| `deadline_cancelled` | Reported by [Search](../search/README.md) when its crawl stage ends early. A known-URL fetch never returns it for a URL: when its route deadline ends, the whole request fails | yes |

The status code of the page does not decide the outcome. A `404`, `403` or `500` page that Crawl4AI reports as successful and that has text is `content`, with its `status_code`.

## Flow

1. When the extractor lacks a requested capability, every URL gets `unsupported_capability` and nothing is fetched.
2. The [URL check](../url-safety/README.md) runs on each URL. A refused URL gets `unsafe_target`.
3. The [Crawl4AI client](crawl4ai-client.md) requests the page. A missing slot, a timeout, a connection error, an API error or an answer over its byte limit ends the URL here.
4. The client gives a received page the first of these outcomes that applies: `malformed_upstream_response`, `unsafe_redirect`, `rate_limited`, `robots_refused`, `challenge`, `upstream_failure`, `unsupported_capability` or `unsupported_content`, `content_too_large`, `empty_shell` or `extraction_empty`.
5. The Markdown cleaner of [Search](../search/README.md) turns the HTML into Markdown. When cleaning gives nothing, the Markdown that Crawl4AI returned is used.
6. A page without text becomes `extraction_empty`, and a cleaning error becomes `local_processing_failure`. Any other page is `content`.

Only a `content` result carries Markdown, raw HTML or a structured payload.

## Limits

- `challenge` is a text match: one of the `CHALLENGE_MARKERS` in `orchestrator/clients/crawl4ai_client.py`, such as `captcha` or `just a moment`, occurs in the first 16,384 characters of the page's Markdown followed by its HTML. A page that only mentions such a phrase there is a `challenge` too.
- For a Crawl4AI API status other than `200`, `status_code` holds the status of the API, not of the target site.
- Thorondor returns page text as untrusted data: every result carries `provenance` `external_web` and `trust` `untrusted`.

## Decision

- [Challenges and empty shells are not content](../../adr/0206-challenges-and-empty-shells-are-not-content.md)
- [A failed URL does not fail the batch](../../adr/0201-a-failed-url-does-not-fail-the-batch.md)
- [Crawl4AI Markdown replaces empty cleaned text](../../adr/0207-crawl4ai-markdown-replaces-empty-cleaned-text.md)
