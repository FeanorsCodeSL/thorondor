# The response is limited by tokens

An agent has a finite context window, and passages differ in length. Assembly therefore fills a token budget with the best evidence instead of returning a fixed number of passages. `max_passages` is an additional, optional limit.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md) and `orchestrator/assembly.py`.
