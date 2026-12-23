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
| `robots_refused` | Crawl4AI refuses the page because of the site's `robots.txt`. It checks that file only for the [site crawler](crawl4ai-client.md#identities), so a known-URL fetch and a search do not get this outcome | no |
| `challenge` | Crawl4AI reports a block, or the page looks like a bot check | no |
| `empty_shell` | The page has no Markdown, its HTML holds a `<script` tag, and fewer than 32 characters of text remain without scripts, styles and tags | no |
| `extraction_empty` | The page has no Markdown and is not an empty shell, or cleaning leaves no text | no |
| `content_too_large` | The page or the Crawl4AI answer exceeds its [byte limit](capabilities-and-content-limits.md#limits) | no |
| `malformed_upstream_response` | The Crawl4AI answer is not JSON or holds no page, or the final URL is over 8,192 bytes or not valid UTF-8 | no |
| `local_processing_failure` | Reading the answer or cleaning the page raises an error in the orchestrator | no |
| `rate_limited` | The target site or the Crawl4AI API answers `429` | yes |
| `upstream_timeout` | The URL was sent, and Crawl4AI does not answer within the [batch deadline](crawl4ai-client.md) or reports that the browser reached `page_timeout` | yes |
| `upstream_failure` | The connection to Crawl4AI fails, its API answers with a status other than `200` and `429`, it reports `success: false` for another reason, or it returns nothing for the URL | yes |
| `capacity_unavailable` | The URL was never sent, because no [crawl slot](crawl4ai-client.md#limits) became free in time | yes |
| `deadline_cancelled` | No route returns it for a URL: when a route deadline ends, the whole request fails | yes |

Of the status codes of a page, only `429` decides the outcome by itself. A `404`, `403` or `500` page that Crawl4AI reports as successful and that has text is `content`, with its `status_code`.

## Flow

1. When the extractor lacks a requested capability, every URL gets `unsupported_capability` and nothing is fetched.
2. The [URL check](../url-safety/README.md) runs on each URL. A refused URL gets `unsafe_target`.
3. The [Crawl4AI client](crawl4ai-client.md) requests the page. A missing slot, a timeout, a connection error, an API error or an answer over its byte limit ends the URL here.
4. The client [classifies](#classification-of-a-received-page) a received page. An answer without a page is `malformed_upstream_response`, and an accepted page without Markdown is `empty_shell` or `extraction_empty`.
5. The Markdown cleaner of [Search](../search/README.md) turns the HTML into Markdown. When cleaning gives nothing, the Markdown that Crawl4AI returned is used.
6. A page without text becomes `extraction_empty`, a page above [`MAX_CONTENT_BYTES`](capabilities-and-content-limits.md#limits) `content_too_large`, and a cleaning error `local_processing_failure`. Any other page is `content`.

Only a `content` result carries Markdown, raw HTML or a structured payload.

## Classification of a received page

`_terminal_outcome_code` in `orchestrator/clients/crawl4ai_client.py` gives the outcome of the first row that applies. `error_message` and `success` are fields of the Crawl4AI answer.

| Order | Condition | Outcome |
|---|---|---|
| 1 | The URL check refuses the final URL | `unsafe_redirect` |
| 2 | Status `429` | `rate_limited` |
| 3 | `error_message` contains `Access denied by robots.txt` | `robots_refused` |
| 4 | `error_message` contains `Blocked by anti-bot protection`, and the reason after it starts with none of `Structural:`, `Near-empty content` and `HTTP 5` | `challenge` |
| 5 | A challenge marker, together with status `403` or `503` or with less than 500 characters of visible text, and not in a text file | `challenge` |
| 6 | `success` is `false`, and `error_message` contains `Timeout` and `ms exceeded` | `upstream_timeout` |
| 7 | `success` is `false` | `upstream_failure` |
| 8 | The content type is not supported | `unsupported_capability` or `unsupported_content` |

- Crawl4AI writes the message of row 4 also for a `404` or `503` page with almost no text. The reasons that row 4 leaves out send such a page to row 7.
- Crawl4AI marks a page as failed when it has little text: the reason then starts with `Structural:` or `Near-empty content`. In a text file, rows 4, 6 and 7 then do not apply and the text is used. A text file is an answer with a status from 200 to 299 and a content type that is supported text other than HTML, such as a `robots.txt` or a JSON answer ([why](../../adr/0243-a-short-text-file-is-content.md)). An HTML page with such a reason is `upstream_failure`.
- A challenge marker is one of the `CHALLENGE_MARKERS`, such as `captcha` or `just a moment`, in the first 16,384 characters of the page's Markdown followed by its `cleaned_html`, or by its `html` when Crawl4AI returned no `cleaned_html`. `cleaned_html` holds no scripts, so a page that only loads a script with such a name is not a challenge.
- Visible text is the text of that HTML without scripts, styles and tags.

## Limits

- A short HTML page that only mentions a challenge marker is a `challenge` too.
- For a Crawl4AI API status other than `200`, `status_code` holds the status of the API, not of the target site.
- Thorondor returns page text as untrusted data: every result carries `provenance` `external_web` and `trust` `untrusted`.

## Decision

- [Challenges and empty shells are not content](../../adr/0206-challenges-and-empty-shells-are-not-content.md)
- [A failed URL does not fail the batch](../../adr/0201-a-failed-url-does-not-fail-the-batch.md)
- [Crawl4AI Markdown replaces empty cleaned text](../../adr/0207-crawl4ai-markdown-replaces-empty-cleaned-text.md)
- [The text of a page comes from its rendered HTML](../../adr/0242-the-text-of-a-page-comes-from-its-rendered-html.md)
- [A page waits for its slots until the batch deadline](../../adr/0236-a-page-waits-for-its-slots-until-the-batch-deadline.md)
- [The size limit counts what is returned](../../adr/0237-the-size-limit-counts-what-is-returned.md)
