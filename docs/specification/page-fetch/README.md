# Page fetch
[System specification](../README.md)

How Thorondor reads pages whose URLs the caller already knows. Read this page before you change fetch outcomes, structured extraction, the page cache, change detection or target watches. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns typed fetch outcomes, structured extraction, the optional page cache, change detection, target watches and the Crawl4AI client.

## How it behaves

`run_fetch` in `orchestrator/fetch_pipeline.py` returns one result with a typed outcome for each of the one to four URLs of a request.

## Where to change it

The fetch path starts in `orchestrator/fetch_pipeline.py`, and the page cache is in `orchestrator/page_cache.py`.

## Source and verification

The [implementation map](../implementation.md) lists the source files, and `orchestrator/tests/test_fetch_pipeline.py`, `orchestrator/tests/test_page_cache.py` and `orchestrator/tests/test_target_watch.py` test them.

## Outcomes to preserve

A target that fails the URL check gets the outcome `unsafe_target` and is never sent to the crawler, which `test_fetch_rejects_unsafe_targets_without_dispatch` in `orchestrator/tests/test_fetch_pipeline.py` proves.

## Surface

The command `python -m orchestrator.page_cache` maintains the cache database with `stats`, `clear-url` and `cleanup`, and `POST /v1/fetch` and the MCP tool `web_fetch` of the [Agent interface](../agent-interface/README.md) reach the fetch path.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
