# An unreadable cache database is set aside

The cache file can be damaged, or written by a newer release. An unreadable file is renamed and a new database is created, so the service starts; a file with a newer schema version stops the startup instead of being changed. The reason for this choice was not recorded.

Governs [Page fetch](../specification/page-fetch/README.md), [Page cache](../specification/page-fetch/page-cache.md) and `orchestrator/page_cache.py`.
