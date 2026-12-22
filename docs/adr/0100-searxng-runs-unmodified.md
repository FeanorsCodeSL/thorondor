# SearXNG runs unmodified behind an HTTP interface

SearXNG is licensed under the AGPL-3.0, whose network clause obliges whoever modifies the software and offers it over a network to offer the modified source to its users. Thorondor pulls the upstream SearXNG image, configures it only through its own files and calls it over HTTP behind the `SearchDiscovery` interface. Configuration is not modification, and the licensing design judged separate programs that talk over HTTP not to be a derivative work, so Thorondor's own code carries no AGPL obligation. The interface also lets another discovery backend take SearXNG's place without a change to the pipeline. Forking or patching SearXNG, or vendoring a copy, was rejected because it creates the obligation.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md), `searxng/`, `orchestrator/clients/searxng_client.py` and `orchestrator/interfaces.py`.
