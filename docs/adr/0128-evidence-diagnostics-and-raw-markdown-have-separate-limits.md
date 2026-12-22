# Evidence, diagnostics and raw Markdown have separate limits

A response can carry passages, URL diagnostics and raw Markdown. Each has its own limit of items and bytes, and `stats` counts what each one leaves out. With one shared limit, optional diagnostics could use up the output the caller asked for.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md), [URL selection](../specification/search/url-selection.md), `orchestrator/pipeline.py` and `orchestrator/models.py`.
