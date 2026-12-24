# URL ranking adds a quarter of the lexical score

Before a page is read, only the title, the snippet and the URL say whether it fits the query. Selection adds `0.25` times the share of the query's terms found there to the upstream score. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [URL selection](../specification/search/url-selection.md) and `orchestrator/selection.py`.
