# Selection favors different engines and domains

The highest scores of a search can all belong to one engine or one site. Selection first takes a URL for each engine not yet represented, then one for each host not yet represented, and only then fills by score. At most three URLs of one host are taken, fewer for a small `max_urls`, unless the candidates or the allowed domains name a single host. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [URL selection](../specification/search/url-selection.md) and `orchestrator/selection.py`.
