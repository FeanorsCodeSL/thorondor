# Check the final URL after the fetch instead of probing redirects first

A public URL can redirect to a target that the check of the requested URL would refuse. The orchestrator applies the same rules to every final URL that differs from the requested one, and does not accept the page as content when they refuse it. An earlier design followed the redirects with `HEAD` requests before the fetch. It was rejected, because those requests left from the orchestrator over its own route and not through the component that controls target connections, and duplicated the request to the site.

Governs [URL safety](../specification/url-safety/README.md), [Final-URL check](../specification/url-safety/final-url-check.md), `orchestrator/clients/crawl4ai_client.py`, `orchestrator/site_pipeline.py` and `orchestrator/fetch_pipeline.py`.
