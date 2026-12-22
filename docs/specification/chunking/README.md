# Chunking
[System specification](../README.md)

How the standalone chunking service splits text into semantic chunks. Read this page before you change segmentation, grouping, fallbacks or chunk offsets. Terms are in the [glossary](../../../GLOSSARY.md).

## What it owns

This capability owns the service in `semantic-chunking-service/`, its strategy versions and its golden files.

## How it behaves

`POST /chunk` groups neighboring segments of a text by the similarity of their embeddings and falls back to grouping by token count when the embedding request fails.

## Where to change it

The algorithm is in `semantic-chunking-service/chunking/cluster_semantic.py`, and the HTTP application is in `semantic-chunking-service/chunking/app.py`.

## Source and verification

The [implementation map](../implementation.md) lists the source files, and `semantic-chunking-service/tests/` tests them.

## Outcomes to preserve

A failed embedding request still returns chunks, with `embedding_degraded` `true`, which `test_embedding_failure_surfaces_fallback_marker` in `semantic-chunking-service/tests/test_app.py` proves.

## Surface

The service answers `POST /chunk`, which the orchestrator calls during a [search](../search/README.md), and `GET /health`.

## Architectural decisions

No decision record governs this capability.

## Topics

This capability has no topics.
