# Agent interface
[System specification](../README.md)

What an agent or a client can call, and what it gets back. Read this page before you change a REST route, an MCP tool, an error shape, a request limit, health, logging or MCP conformance. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns the REST and MCP contracts, error shapes, request limits, health, logging and MCP conformance.

## How it behaves

The MCP tools `web_search`, `web_fetch`, `web_map` and `web_crawl` run the same operations as `POST /v1/search`, `POST /v1/fetch`, `POST /v1/map` and `POST /v1/crawl`, and crawl jobs are available only over REST.

## Where to change it

The routes are in `orchestrator/app.py`, the HTTP MCP tools are in `orchestrator/mcp_server.py`, the stdio MCP tools are in `thorondor_cli/mcp_proxy.py`, and the request and response models are in `orchestrator/models.py`.

## Source and verification

The [implementation map](../implementation.md) lists the source files, and `orchestrator/tests/test_app_rest.py`, `orchestrator/tests/test_mcp.py`, `orchestrator/tests/test_mcp_wire.py` and `thorondor_cli/tests/test_mcp_proxy.py` test them.

## Outcomes to preserve

`GET /health` answers without contacting any other service, which `test_health_is_process_only` in `orchestrator/tests/test_app_rest.py` proves.

## Surface

The orchestrator serves `POST /v1/search`, `POST /search`, `POST /v1/fetch`, `POST /v1/map`, `POST /v1/crawl`, the `/v1/crawl/jobs` routes, `GET /health` and the MCP endpoint `/mcp`, and the command `thorondor-mcp` serves the four MCP tools over stdio.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
