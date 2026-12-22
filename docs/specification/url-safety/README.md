# URL safety
[System specification](../README.md)

Which addresses Thorondor may contact, how it identifies a URL, and how the crawler's network traffic is isolated. Read this page before you change an address rule, a URL key or a crawler network. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns the address policy for URLs, URL identity, the isolated egress of the crawler and the proxy in `ssrf-proxy/`.

## How it behaves

`is_safe_crawl_url` in `orchestrator/url_safety.py` accepts an `http` or `https` URL only when none of its host's addresses is in a blocked category or on the list of blocked addresses, and it rejects a host that does not resolve.

## Where to change it

The address policy is in `orchestrator/url_safety.py`, URL identity is in `orchestrator/url_identity.py`, and `scripts/check_compose_egress.py` holds the rules for the crawler's networks.

## Source and verification

The [implementation map](../implementation.md) lists the source files, and `orchestrator/tests/test_url_safety_async.py`, `orchestrator/tests/test_url_identity.py`, `orchestrator/tests/test_ssrf_proxy.py` and `orchestrator/tests/test_compose_egress.py` test them.

## Outcomes to preserve

A discovered URL that points to a blocked address is dropped before selection and never reaches the crawler, which `test_unsafe_seed_urls_drop_before_selection_and_extraction` in `orchestrator/tests/test_pipeline.py` proves.

## Surface

The command `python scripts/check_compose_egress.py` checks a rendered Compose configuration from standard input, and the [Agent interface](../agent-interface/README.md) lists the routes and tools whose URLs this capability checks.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
