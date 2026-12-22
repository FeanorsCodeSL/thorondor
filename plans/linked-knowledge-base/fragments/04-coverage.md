# Coverage of site-crawl

Line numbers are those of commit `c831736`. Target pages are in `docs/specification/site-crawl/` unless the row names another path. "Values" are the default and range of an environment variable, which `docs/specification/deployment/` owns.

## Legacy passages

| Legacy lines | Treatment | Target or reason |
|---|---|---|
| `README.md:42` | linked | `README.md`, `Surface`: the map, crawl and job routes; the route list belongs to `agent-interface` |
| `README.md:428-430` | moved | `site-map.md`, `crawl-scope.md` |
| `README.md:431-432` | moved | `site-map.md`, `crawl-scope.md`; the field list belongs to `agent-interface` |
| `README.md:433-436` | moved | `crawl-jobs.md` |
| `README.md:437-438` | moved | `crawl-jobs.md`, `job-storage-and-recovery.md`, `bounded-crawl.md` |
| `README.md:439-446` | linked | The request example belongs to `agent-interface` |
| `README.md:447-448` | moved | `crawl-jobs.md`. Corrected: the job status holds counters and no page results, which have their own route |
| `README.md:460` | linked | `agent-interface` lists the tools; what a map and a crawl return is in `site-map.md` and `bounded-crawl.md` |
| `README.md:664-665`, `README.md:670-671` | linked | Values; the effect is in `site-map.md` and `bounded-crawl.md` |
| `README.md:702` | moved | `robots-policy.md`: the variable does not change the policy of map and crawl. Values linked |
| `README.md:704` | moved | `robots-policy.md`. Values linked |
| `README.md:705-707` | moved | `politeness.md`. Values linked |
| `README.md:708-709` | moved | `robots-policy.md`. Values linked |
| `README.md:710-712` | moved | `sitemaps.md`. Values linked |
| `README.md:728-744` | moved | `crawl-jobs.md`, `bounded-crawl.md`, `job-storage-and-recovery.md`. Values linked |
| `README.md:926` | linked | Troubleshooting belongs to `deployment`; the effect of robots rules is in `robots-policy.md` |
| `AGENTS.md:6-7` | linked | `README.md`, `What it owns`: site mapping, bounded crawling and durable crawl jobs |
| `AGENTS.md:12-13` | linked | `README.md`, `Surface`: the job routes have no tool |
| `AGENTS.md:31-32` | moved | `site-map.md`, `robots-policy.md`, `crawl-scope.md`. The rule "map and crawl are live and bounded" is in `README.md`, `How it behaves` |
| `AGENTS.md:33-35` | moved | `bounded-crawl.md`, `crawl-jobs.md` |
| `AGENTS.md:54-55` | moved | `job-storage-and-recovery.md` for the job store; the page cache belongs to `page-fetch` |
| `AGENTS.md:55-56` | moved | `README.md`, `How it behaves`, and `job-storage-and-recovery.md`: REST only, one process, one replica |
| `AGENTS.md:56-58` | moved | `crawl-jobs.md` and `docs/adr/0302-crawl-jobs-have-no-webhooks-or-schedules.md` for jobs. The part about browser actions and follow-up actions belongs to `page-fetch`; the name of another product is dropped |
| `AGENTS.md:119-120` | dropped | A route to a deleted page; `docs/README.md` and the capability list replace it |
| `AGENTS.md:135-137` | linked | A working rule of `engineering`; the cancellation, limits and robots policy it names are in `crawl-jobs.md`, `site-map.md` and `robots-policy.md` |
| `docs/architecture/overview.md:9` | moved | `README.md`, `How it behaves` (live, no page cache) and `robots-policy.md` (snapshot lifetime) |
| `docs/architecture/overview.md:17` | moved | `crawl-jobs.md`, `crawl-scope.md`; the route list belongs to `agent-interface` |
| `docs/architecture/overview.md:19` | moved | `job-storage-and-recovery.md` for the job store and its worker; the rest belongs to `deployment` |
| `docs/architecture/overview.md:136` | moved | `site-map.md`, `crawl-scope.md`, `robots-policy.md`, `sitemaps.md` |
| `docs/architecture/overview.md:137-138` | moved | `crawl-jobs.md`, `job-storage-and-recovery.md` |
| `docs/architecture/overview.md:175` | moved | `README.md`, `How it behaves` |
| `docs/architecture/overview.md:176` | linked | Schedules of target watches belong to `page-fetch`; jobs have none, `crawl-jobs.md` |
| `docs/architecture/pipeline-workflow.md:72-74` | moved | `site-map.md`, `sitemaps.md` |
| `docs/architecture/pipeline-workflow.md:75-76` | moved | `crawl-scope.md`, `politeness.md`, `bounded-crawl.md` |
| `docs/architecture/pipeline-workflow.md:77-80` | moved | `crawl-jobs.md` |
| `docs/architecture/pipeline-workflow.md:81-82` | moved | `job-storage-and-recovery.md`, `crawl-jobs.md`. Corrected: an attempt that reached its deadline is repeated even when pages succeeded |
| `docs/architecture/security.md:9` | linked | `url-safety`; where the check applies in a traversal is in `crawl-scope.md`, `robots-policy.md` and `sitemaps.md` |
| `docs/architecture/security.md:13` | linked | The limits of a traversal are in `site-map.md`, `robots-policy.md` and `sitemaps.md`; request limits belong to `agent-interface` |
| `docs/architecture/security.md:118` | moved | `crawl-jobs.md` for the job scope; missing authentication belongs to `agent-interface` |
| `docs/architecture/security.md:123` | moved | `robots-policy.md`. The sentence on applicable law is dropped: it states no behavior |
| `docs/architecture/security.md:125` | moved | `job-storage-and-recovery.md`, `crawl-jobs.md` |
| `docs/architecture/security.md:130` | moved | `crawl-jobs.md`, `job-storage-and-recovery.md` |
| `docs/architecture/security.md:131` | linked | Admission belongs to `agent-interface`; the two limits of jobs are in `crawl-jobs.md` |
| `docs/architecture/configuration-reference.md:34-35` | linked | Values; the effect is in `site-map.md` and `bounded-crawl.md` |
| `docs/architecture/configuration-reference.md:62-78` | moved | `crawl-jobs.md`, `bounded-crawl.md`, `job-storage-and-recovery.md`. Values linked |
| `docs/architecture/configuration-reference.md:79-80` | moved | `job-storage-and-recovery.md` |
| `docs/architecture/configuration-reference.md:106` | moved | `robots-policy.md`. Values linked |
| `docs/architecture/configuration-reference.md:108` | moved | `robots-policy.md`. Values linked |
| `docs/architecture/configuration-reference.md:109-111` | moved | `politeness.md`. Values linked |
| `docs/architecture/configuration-reference.md:112-113` | moved | `robots-policy.md`. Values linked |
| `docs/architecture/configuration-reference.md:114-116` | moved | `sitemaps.md`. Values linked |
| `docs/architecture/configuration-reference.md:276` | linked | Validation belongs to `deployment` |
| `docs/architecture/url-identity-and-outcomes.md:5` | linked | Jobs reuse the deduplication key: `crawl-scope.md`, `crawl-jobs.md`; URL identity belongs to `url-safety` |
| `docs/architecture/url-identity-and-outcomes.md:7` | linked | As the row above |
| `docs/architecture/url-identity-and-outcomes.md:59` | moved | `sitemaps.md` for `lastmod`; page dates belong to `search` |
| `docs/architecture/url-identity-and-outcomes.md:70-71` | moved | `site-map.md`, `Outcome`. Corrected: map and crawl return the same values, `no_admitted_urls`, `limit_reached` and `robots_refused` among them, and never `failed` |
| `docs/architecture/url-identity-and-outcomes.md:73` | moved | `crawl-jobs.md`, `States` |
| `docs/architecture/url-identity-and-outcomes.md:79` | linked | Access belongs to `agent-interface`; the job scope is in `crawl-jobs.md` |
| `docs/architecture/deployment.md:102-107` | moved | `job-storage-and-recovery.md`, `bounded-crawl.md`, `crawl-jobs.md`; the volume belongs to `deployment` |
| `docs/architecture/deployment.md:161` | linked | The robots token is in `robots-policy.md`; the outbound identity belongs to `page-fetch` and its values to `deployment` |
| `docs/architecture/deployment.md:381-383` | linked | Upgrades belong to `deployment`; the one-replica rule is in `README.md` and `job-storage-and-recovery.md` |
| `docs/architecture/dependencies.md:60` | moved | `job-storage-and-recovery.md` for the job store; the page cache belongs to `page-fetch` |
| `docs/architecture/dependencies.md:104` | linked | Crawl4AI serves every request of a traversal: `robots-policy.md`, `sitemaps.md`; the client belongs to `page-fetch` |
| `SECURITY.md:22`, `SECURITY.md:26` | linked | Ticket 11 rewrites the page; the facts are in `crawl-jobs.md` and `job-storage-and-recovery.md` |
| `.agents/skills/thorondor-web-search/SKILL.md:15-16`, `.agents/skills/thorondor-web-search/SKILL.md:23-24` | linked | Ticket 11 corrects the skill; the behavior is in `site-map.md` and `bounded-crawl.md` |

## Decision candidates

| Candidate of the note | Record, or reason for none |
|---|---|
| Crawl jobs use SQLite, one worker, a single replica, REST only | `0300` for storage and process, `0301` for REST only |
| Crawl jobs kept out of MCP, reason not recorded | `0301` |
| No queue, vector corpus, scheduler, browser actions or second persistence backend | `0300` for the queue and the second backend, `0302` for the scheduler of jobs. The vector corpus belongs to `search`, and browser actions to `page-fetch` |
| Atomic idempotency claim with a request fingerprint | `0303` |
| Absolute retention; reads do not extend it | `0304` for jobs. The page cache belongs to `page-fetch` |
| Persisting raw HTML in jobs is opt-in; retained records are capped | `0305` and `0306` |
| `CRAWL_SYNC_MAX_PAGES=10` | `0307` |
| Job recovery restarts from the seed and deduplicates | `0308` |
| Path globs, no caller regular expressions | `0314` |
| Sitemap and link traversal fused; search augmentation opt-in | `0315` |
| Sitemap `lastmod` is untrusted modification data, never a publication date | `0316` |
| Own RFC 9309 policy; unreachable robots refuses | `0317` |
| 60-second TTL for unreachable robots snapshots | `0318` |
| 403 and 429 trigger a cooldown; no stealth | `0319` |
| Deadlines cancel the pending work | None here: `orchestrator/resource_policy.py` implements it, so `agent-interface` owns it |
| One configured crawler identity | None here: `orchestrator/clients/crawl4ai_client.py` sends the identity, so `page-fetch` owns it |
| Closed reason codes | None here: `orchestrator/outcome_codes.py` holds them, so `agent-interface` owns it |
| Not in the note: retries, cancellation, corrupt databases, one admission policy, default scope | `0309`, `0310`, `0311`, `0312` and `0313`, from the web-intelligence plan (`17104ff^`), lines 370 to 373, 499, 500, 510 and 521 |
