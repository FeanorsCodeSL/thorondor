# Change detection
[Page fetch](README.md) · [System specification](../README.md)

How a fetch reports that a page is new, unchanged, changed or removed, and how it summarizes the difference. Read this page before you change `_page_change` in `orchestrator/fetch_pipeline.py`, `orchestrator/diffing.py` or a `PAGE_DIFF_*` variable. A change of one element of the page is the subject of [Target watches](target-watches.md).

A fetch is compared with the stored page of the same [cache key](page-cache.md#cache-key), so `change` and `diff` exist only when the [page cache](page-cache.md) serves the request. They are empty for a `bypass` result and for an outcome that is not stored, such as a timeout. To compare with the live page before the stored one expires, set `force_refresh`.

## States

| `change.state` | Meaning |
|---|---|
| `new` | No page is stored for the key |
| `same` | The SHA-256 of the cleaned Markdown and the status code both equal the stored ones |
| `changed` | The hash or the status code differs |
| `removed` | The status code is `404` or `410`, whatever was stored before |

`change` also holds the previous and the current hash and status code. A stored page that is returned without a fetch reports `same`, or `removed` for a `404` or `410`. A page that comes back after a removal is `changed`.

## Flow

1. The hash is taken from the cleaned Markdown, even when the request did not ask for `markdown`.
2. The state is chosen by the table above, `removed` first.
3. For any state other than `same`, `bounded_diff` compares the Markdown line by line. A new page is compared with an empty text. Equal texts, such as a change of status only, give no `diff`.
4. `diff` holds the line counts of both versions, the added lines, the removed lines, and the changed sections: the nearest Markdown heading above each changed line, in either version.

## Limits

- When one version has more than `PAGE_DIFF_MAX_INPUT_LINES` lines, or the product of both line counts exceeds `PAGE_DIFF_MAX_OPERATIONS`, no lines are compared. `diff` then holds only the line counts, with `truncated` `true`.
- At most `PAGE_DIFF_MAX_OUTPUT_LINES` added lines, removed lines and sections are returned, each cut to 1,024 characters. More than that sets `truncated`.
- `\r\n` and `\r` count as `\n`.
- Any change of the text counts, an advertisement or a timestamp included.
- A page that is read at its [machine-readable address](crawl4ai-client.md#machine-readable-addresses) once and at its normal address the next time is `changed`, because the two texts differ. A used-up allowance or a [watch](target-watches.md) between two fetches causes this.
- The history of a page ends with its [retention](page-cache.md#retention): the next fetch is `new`.

## Decision

- [A page change compares text and status](../../adr/0230-a-page-change-compares-text-and-status.md)
- [Page diffs stop at fixed limits](../../adr/0231-page-diffs-stop-at-fixed-limits.md)
