# Glossary terms of site-crawl

## Language

### Site map and crawl

**Site map**:
The list of URLs that Thorondor finds on one site, each with its sources, its states and the reason when it was left out.
_Avoid_: sitemap (the XML file a site publishes), site index.

**Sitemap**:
The XML file in which a site lists its own URLs or its other sitemaps.
_Avoid_: site map (the list Thorondor returns).

**Crawl**:
A site map that also returns the content of the pages it fetched, within limits on pages, depth and URLs.
_Avoid_: scrape, spider; crawl for the reading of a known URL (that is a fetch).

**Seed**:
The URL at which a site map or crawl starts.
_Avoid_: root, start page.

**Effective URL**:
The final URL of the seed after its redirects. Its origin and directory set the crawl scope.
_Avoid_: canonical URL (a claim that a page makes about itself).

**Crawl scope**:
The set of URLs that a site map or crawl may fetch: by default those in the origin and directory of the effective URL.
_Avoid_: job scope (the label that separates the jobs of callers), domain filter.

**Admitted**:
Accepted for fetching after the scope, address and robots checks. A URL that is not admitted is filtered.
_Avoid_: allowed (what one robots rule says), selected (what search does with its candidates).

**Robots snapshot**:
The robots rules of one origin as read at one moment, with the state available, unavailable or unreachable.
_Avoid_: robots cache entry.

**Politeness**:
The spacing between requests to one host.
_Avoid_: rate limit (the refusal of callers when all slots are in use), throttling.

**Cooldown**:
The longer pause of one host after it answered 403 or 429.
_Avoid_: backoff (the wait before a crawl job repeats an attempt), ban.

### Crawl jobs

**Crawl job**:
A crawl that is stored and runs in the background, so that a caller can poll it, read partial results, cancel it and find it again after a restart.
_Avoid_: task, asynchronous crawl.

**Job scope**:
The label that separates the crawl jobs of different callers. It does not authenticate a caller.
_Avoid_: tenant, user, crawl scope (the URLs a crawl may fetch).

**Idempotency claim**:
The hold that a create request takes on its idempotency key inside a job scope. It lasts until the job expires.
_Avoid_: lock, deduplication (two URLs or documents that are the same).

**Attempt**:
One run of a crawl job from its seed. A retry and a restart each start a new attempt.
_Avoid_: retry (only the attempts after the first).

**Expired job**:
A finished job whose results are deleted and whose record remains for a short time to say so.
_Avoid_: tombstone (a cached record of a page that answered 404 or 410).
