# A short text file is content

Crawl4AI reports a page with little text as failed, because such a page is often a block notice. It does the same for a `robots.txt` of two lines or a short JSON answer, and delivers the text all the same. A text file, which is an answer with a status from 200 to 299 and a supported text type other than HTML, is therefore used in spite of that report. Treating it as a failure was rejected: the rules of a site were then unreadable, and every site with a short `robots.txt` would have been closed to a site map and a crawl. Reading it as an empty file was rejected too, because an empty `robots.txt` allows everything. An HTML page with little text stays a failure.

Governs [Page fetch](../specification/page-fetch/README.md), [Fetch outcomes](../specification/page-fetch/fetch-outcomes.md), [Robots policy](../specification/site-crawl/robots-policy.md) and `orchestrator/clients/crawl4ai_client.py`.
