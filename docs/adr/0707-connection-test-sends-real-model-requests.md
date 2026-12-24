# The connection test sends real model requests

A person who enters the address of a model server wants to know whether searches will work with it. The test sends a minimal rerank request with the same body the orchestrator sends, and a minimal embedding request. The rejected alternative for the reranker was a request to its health route: that one can succeed while every real search fails, because the model name is wrong or blank.

Governs [Configurator](../specification/configurator/README.md), [Endpoints and host overlay](../specification/configurator/endpoints-and-host-overlay.md) and `thorondor_cli/probe.py`.
