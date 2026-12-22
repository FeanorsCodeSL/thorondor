# Glossary terms of ticket 03

## Fetch

**Fetch outcome**:
The one word that says how the fetch of a URL ended, such as `content`, `challenge` or `upstream_timeout`. Each URL of a request has its own.
_Avoid_: terminal outcome, error, status (the HTTP status code of the page)

**Fetch capability**:
Something a request asks of a fetch: Markdown, links, metadata, raw HTML, or permission to read a PDF or a document.
_Avoid_: capability alone (an area of the system specification), feature

**Challenge**:
A page that a site shows instead of its content to check that the reader is a person.
_Avoid_: captcha (one kind of challenge), block

**Empty shell**:
A page that holds scripts and almost no text, because the content appears only when the scripts run.
_Avoid_: blank page, SPA

**Structured format**:
A kind of structured output that a request names: `links`, `tables`, `json_ld` or `json_schema`.
_Avoid_: structured profile, profile (a set of search limits)

**Schema extraction**:
Filling a caller's schema with values from a page, proposed by a language model and accepted only with exact evidence.
_Avoid_: model extraction, JSON mode

**Page cache**:
The optional store of fetched pages that only known-URL fetches use.
_Avoid_: corpus, index, crawl cache

**Stale window**:
The time after a stored page stops being fresh in which a request may still ask to get it while it is refreshed.
_Avoid_: grace period, retention (the time until the stored page is deleted)

**Removal record**:
A stored `404` or `410` answer that shows that a page is gone.
_Avoid_: tombstone (the status kept for an expired crawl job)

**Page change**:
The result of comparing a fetched page with its stored version: new, same, changed or removed.
_Avoid_: diff (the list of lines that differ), update

**Target watch**:
A check of one element of a page for a move from one declared state to another. It runs only when a caller asks.
_Avoid_: monitor, alert, subscription

**Baseline**:
The last state in which the target of a watch was found, and with which the next check compares.
_Avoid_: snapshot (the robots rules kept for a site), history
