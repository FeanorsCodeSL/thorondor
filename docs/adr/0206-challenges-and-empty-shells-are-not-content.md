# Challenges and empty shells are not content

Many sites answer with a bot check or with a page that only holds scripts. Such a page gets the outcome `challenge` or `empty_shell` and is never returned, chunked or stored as evidence, because it is not the content of the URL. Thorondor does not try to pass the check: evading challenges was rejected as a feature.

Governs [Page fetch](../specification/page-fetch/README.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md) and `orchestrator/clients/crawl4ai_client.py`.
