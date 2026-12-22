# Search
[System specification](../README.md)

How a query becomes ranked, cited passages from the live web. Read this page before you change planning, discovery, selection, cleaning, reranking or response assembly. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns the path from a query to ranked passages with citations, including the SearXNG configuration.

## How it behaves

`run_search` in `orchestrator/pipeline.py` plans sub-queries, discovers URLs through SearXNG, selects and reads pages, has their cleaned Markdown split into chunks, reranks the chunks and assembles passages with citations.

## Where to change it

The stages meet in `orchestrator/pipeline.py`, and `searxng/settings.yml` lists the enabled search engines.

## Source and verification

The [implementation map](../implementation.md) lists the source files, and `orchestrator/tests/test_pipeline.py` runs the whole path with the fakes of `orchestrator/fakes.py`.

## Outcomes to preserve

A search whose reranker is down returns passages with `stats.reranked` `false`, which `test_reranker_down_degrades_not_fails` in `orchestrator/tests/test_pipeline.py` proves.

## Surface

This capability has no entry point of its own; `POST /v1/search`, `POST /search` and the MCP tool `web_search` of the [Agent interface](../agent-interface/README.md) reach it.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
