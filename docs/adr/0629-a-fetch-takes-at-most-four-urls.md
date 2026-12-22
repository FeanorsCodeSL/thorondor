# A fetch takes at most four URLs

`POST /v1/fetch` and `web_fetch` read pages that the caller already knows, and each page is a request of its own to Crawl4AI. `MAX_FETCH_URLS` in `thorondor_contracts.py` limits one request to four URLs, and the request model refuses more before any work starts. The reason for this choice was not recorded.

Governs [Agent interface](../specification/agent-interface/README.md), [Request fields](../specification/agent-interface/request-fields.md), [Page fetch](../specification/page-fetch/README.md), `thorondor_contracts.py` and `orchestrator/models.py`.
