# Navigation rows of site-crawl

## docs/README.md

| If you need to… | Start here |
|---|---|
| Run crawl jobs, or know why one process owns the job database | [Job storage and recovery](specification/site-crawl/job-storage-and-recovery.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the row "Change a site map, a site crawl or a crawl job".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change the traversal, the limits or the outcome of a site map or crawl | [Site map](specification/site-crawl/site-map.md), [Bounded crawl](specification/site-crawl/bounded-crawl.md) | `orchestrator/site_pipeline.py` | `orchestrator/tests/test_site_pipeline.py` |
| Change which URLs a crawl may fetch | [Crawl scope](specification/site-crawl/crawl-scope.md) | `orchestrator/crawl_policy.py` | `orchestrator/tests/test_crawl_policy.py` |
| Change how robots files or sitemaps are read, or how requests to a host are spaced | [Robots policy](specification/site-crawl/robots-policy.md), [Sitemaps](specification/site-crawl/sitemaps.md), [Politeness](specification/site-crawl/politeness.md) | `orchestrator/robots_policy.py`, `orchestrator/sitemap_policy.py`, `orchestrator/politeness.py` | `orchestrator/tests/test_robots_policy.py`, `orchestrator/tests/test_sitemap_policy.py`, `orchestrator/tests/test_politeness.py` |
| Change a crawl job, its storage or its recovery | [Crawl jobs](specification/site-crawl/crawl-jobs.md), [Job storage and recovery](specification/site-crawl/job-storage-and-recovery.md) | `orchestrator/crawl_jobs.py`, `orchestrator/crawl_job_store.py` | `orchestrator/tests/test_crawl_jobs.py`, `orchestrator/tests/test_crawl_job_api.py`, `scripts/test-crawl-jobs-compose.sh` |

## docs/specification/README.md

The journey "An agent maps or crawls one site" and the capability row are correct as they are. This step can follow step 4 of the journey:

5. A crawl job stores each result as it arrives, and the agent polls the job until it is finished ([Site crawl](site-crawl/README.md)).

## docs/specification/implementation.md

The existing rows are correct. No new row.

## docs/specification/references.md

| Question | Material |
|---|---|
| What does the robots standard say? | [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309); what Thorondor's parser does is in [Robots policy](site-crawl/robots-policy.md) |
| How is the recovery of a crawl job proved? | `bash scripts/test-crawl-jobs-compose.sh`, described in [Job storage and recovery](site-crawl/job-storage-and-recovery.md#verification) |

## docs/adr/README.md

Paste this group under `## Site crawl`.

- [Crawl jobs use SQLite with one process, one worker and one replica](0300-crawl-jobs-use-sqlite-in-one-process.md)
- [Crawl jobs are offered over REST only](0301-crawl-jobs-are-rest-only.md)
- [Crawl jobs have no webhooks and no schedules](0302-crawl-jobs-have-no-webhooks-or-schedules.md)
- [An idempotency key is claimed atomically with a request fingerprint](0303-idempotency-keys-are-claimed-atomically.md)
- [Job retention is absolute](0304-job-retention-is-absolute.md)
- [Crawl jobs and their raw HTML are stored only when the operator opts in](0305-job-persistence-is-opt-in.md)
- [The job store caps its records and its concurrent operations](0306-job-records-and-operations-are-capped.md)
- [The page boundary between a synchronous crawl and a job is advice](0307-synchronous-page-boundary-is-advice.md)
- [An interrupted job restarts from its seed](0308-interrupted-jobs-restart-from-the-seed.md)
- [A crawl that returned a successful page is not retried](0309-crawls-with-a-successful-page-are-not-retried.md)
- [Job cancellation is cooperative](0310-job-cancellation-is-cooperative.md)
- [A corrupt job database is set aside and a newer one stops the start](0311-corrupt-job-databases-are-set-aside.md)
- [Map and crawl share one admission policy](0312-map-and-crawl-share-one-admission-policy.md)
- [The default scope is the origin and directory of the seed's final URL](0313-default-scope-is-the-seed-directory.md)
- [Path filters are globs, not regular expressions](0314-path-filters-are-globs.md)
- [Discovery combines sitemaps and links, and search is optional](0315-discovery-combines-sitemaps-and-links.md)
- [Sitemap `lastmod` is modification data that is not trusted](0316-sitemap-lastmod-is-untrusted-modification-data.md)
- [The robots policy is first-party and refuses an unreachable origin](0317-first-party-robots-policy.md)
- [An unreachable robots snapshot lasts at most 60 seconds](0318-unreachable-robots-snapshots-last-sixty-seconds.md)
- [A block starts a cooldown, never an evasion](0319-blocks-start-a-cooldown.md)

## docs/specification/stories.md

None: this capability has no product contract.
