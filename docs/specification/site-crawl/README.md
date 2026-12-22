# Site crawl
[System specification](../README.md)

How Thorondor maps and crawls one site within limits. Read this page before you change the crawl scope, robots and sitemap handling, politeness or durable crawl jobs. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns site maps, bounded site crawls, the robots and sitemap policies, politeness between requests to one host, and durable crawl jobs.

## How it behaves

`run_map` and `run_crawl` in `orchestrator/site_pipeline.py` discover URLs from sitemaps, page links and, on request, search results inside the scope of the seed URL, and a crawl also returns the page results.

## Where to change it

The traversal is in `orchestrator/site_pipeline.py`, the scope rules are in `orchestrator/crawl_policy.py`, and the jobs are in `orchestrator/crawl_jobs.py` and `orchestrator/crawl_job_store.py`.

## Source and verification

The [implementation map](../implementation.md) lists the source files, `orchestrator/tests/test_site_pipeline.py` and `orchestrator/tests/test_crawl_jobs.py` test them, and `scripts/test-crawl-jobs-compose.sh` tests recovery after an interruption.

## Outcomes to preserve

A crawl enters a parent path or a subdomain of its seed only when the request opts in, which `test_parent_path_and_subdomain_are_explicit_opt_ins` in `orchestrator/tests/test_crawl_policy.py` proves.

## Surface

This capability has no entry point of its own; `POST /v1/map`, `POST /v1/crawl`, the `/v1/crawl/jobs` routes and the MCP tools `web_map` and `web_crawl` of the [Agent interface](../agent-interface/README.md) reach it.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
