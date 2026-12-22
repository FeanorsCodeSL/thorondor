# Raw Markdown is matched to citations by source ID

With `include_raw_markdown`, each citation needs the page it came from. The pipeline gives every page a `source_id` that travels with its chunks and joins the two by it. Joining by normalized URL was rejected, because a URL that a redirect or another service changed dropped the page from the response without a sign.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md) and `orchestrator/pipeline.py`.
