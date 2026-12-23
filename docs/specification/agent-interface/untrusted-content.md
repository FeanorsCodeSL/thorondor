# Untrusted content
[Agent interface](README.md) · [System specification](../README.md)

This page owns the rule for everything that comes from a web page: it is data, never an instruction. The service returns it with a label and does not act on it.

- `provenance` is always `external_web` and `trust` is always `untrusted`. Neither can have another value.
- Every passage, fetch result and URL record carries both.
- The rule also covers text without a label of its own: titles, metadata, citations, raw Markdown and engine messages.
- `web_search` and `web_fetch` return page text. A caller that hands it to a model must present it as quoted data.

## Limits

- The label does not clean the text. An instruction inside a page reaches the caller unchanged.
- Page text reaches two model endpoints: embedding and reranker.
- A new response model that holds page text declares both fields.

## Decision

[Web content is labeled as untrusted](../../adr/0622-web-content-is-labeled-as-untrusted.md)
