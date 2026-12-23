# Pipeline stages sit behind Protocol interfaces

The orchestrator passes a request through an ordered pipeline whose stages call services outside its process or run in-process modules: SearXNG, Crawl4AI, in-process semantic chunking (calling an embedding server) and a reranker. Each stage is a small, single-purpose Python `Protocol` in `orchestrator/interfaces.py` with a production implementation and deterministic fakes, so that a test replaces the stage without a network and a deployment can replace its implementation, such as another discovery backend in place of SearXNG, without a change to the pipeline.

Governs [Engineering](../specification/engineering/README.md), [Search](../specification/search/README.md), [Page fetch](../specification/page-fetch/README.md), `orchestrator/interfaces.py`, `orchestrator/pipeline_seams.py`, `orchestrator/types.py` and `orchestrator/fakes.py`.
