# Coverage of ticket 03

Line numbers are those of `c831736`. "Page fetch" pages are under `docs/specification/page-fetch/`. A row covers the part of its lines that is about this capability; the ticket named in the reason covers the rest.

## Legacy passages

| Legacy lines | Result | Target or reason |
|---|---|---|
| `README.md:9-16` | moved | `structured-formats.md`, `change-detection.md`, `target-watches.md` and record `0235`; the mention of Tengwar is dropped |
| `README.md:414-416` | moved | `fetch-outcomes.md`, `capabilities-and-content-limits.md`; fields in `agent-interface` (07) |
| `README.md:418` | moved | `structured-formats.md`, `schema-extraction.md` |
| `README.md:420` | moved | `structured-formats.md`, record `0213`. The claim that `json_schema` alone avoids a raw HTML copy is dropped: the request is the same |
| `README.md:422` | moved | `fetch-outcomes.md` |
| `README.md:424` | moved | `page-cache.md`, `change-detection.md`; corrected: `cache.state` is always present. The `304` text is reduced to the fact that the production extractor does not revalidate |
| `README.md:426` | moved | `target-watches.md`, with its need for the page cache |
| `README.md:432` | linked | `structured-formats.md` for the shared formats; the rest is `site-crawl` (04) |
| `README.md:494-496` | linked | `page-cache.md` for what the cache serves; the MCP hints are `agent-interface` (07) |
| `README.md:675` | moved | `capabilities-and-content-limits.md`, corrected: an oversized page is rejected, not cut; the default is `deployment` (09) |
| `README.md:694-704` | moved | `crawl4ai-client.md`, corrected: `CRAWL_TIMEOUT_S` limits the batch; defaults are `deployment` (09), and line 698 is `search` (02) |
| `README.md:714-726` | moved | `page-cache.md`, `change-detection.md`; defaults and validation are `deployment` (09) |
| `README.md:790-796` | moved | `schema-extraction.md`; defaults are `deployment` (09), planning is `search` (02) |
| `AGENTS.md:27-30` | moved | `README.md` and topics of page fetch |
| `AGENTS.md:39-41` | moved | `structured-formats.md`, `schema-extraction.md`: "explicit, bounded and source-addressed", verified in `extract_structured` and `FetchRequest` |
| `AGENTS.md:41-43` | moved | `schema-extraction.md`, records `0214`, `0215`, `0217`: configured model only, local validation, exact evidence, all-or-nothing; verified in `apply_schema_extraction` |
| `AGENTS.md:43-45` | moved | `structured-formats.md`, record `0213`; corrected: the request is accepted, the watch is `unsupported` and the refresh fields have no effect |
| `AGENTS.md:54-55` | moved | `page-cache.md`, record `0220`; the volume is `deployment` (09), crawl jobs are `site-crawl` (04) |
| `AGENTS.md:56-58` | moved | `target-watches.md`, record `0235`; the mention of Tengwar is dropped |
| `AGENTS.md:100-101` | moved | `page-cache.md`, record `0220`: only a known-URL fetch uses the cache |
| `AGENTS.md:103` | moved | `fetch-outcomes.md`, `structured-formats.md`: page text and structured values are untrusted |
| `AGENTS.md:106-107` | moved | `schema-extraction.md`, record `0214` |
| `AGENTS.md:109` | linked | `crawl4ai-client.md` and record `0200` for the use over HTTP; the image is `deployment` (09) |
| `AGENTS.md:133-138` | linked | `fetch-outcomes.md` for typed outcomes, `page-cache.md` for the default without persistence; the working rules are `engineering` (10) |
| `AGENTS.md:164-166` | moved | `structured-formats.md`, `schema-extraction.md`, record `0217` |
| `CONTRIBUTING.md:47-50` | linked | `structured-formats.md`, `schema-extraction.md` and records `0210`, `0214`, `0216`, `0233`; the page is rewritten by ticket 11 |
| `SECURITY.md:24` | linked | `schema-extraction.md`; the page is rewritten by ticket 11 |
| `SECURITY.md:26` | linked | `page-cache.md`; the page is rewritten by ticket 11 |
| `.agents/skills/thorondor-web-search/SKILL.md:27-29` | linked | `structured-formats.md`. Ticket 11 corrects the skill: only `structured_formats` gives typed output, and `json_schema` needs `extraction_schema` |
| `docs/architecture/overview.md:9` | moved | `page-cache.md`; the persistent corpus is `search` (02), the robots cache is `site-crawl` (04) |
| `docs/architecture/overview.md:63-65` | moved | `crawl4ai-client.md`; Crawl4AI internals and the image are `deployment` (09) |
| `docs/architecture/overview.md:83-85` | moved | `schema-extraction.md`; planning is `search` (02) |
| `docs/architecture/overview.md:87-102` | moved | `structured-formats.md`, `schema-extraction.md`, `change-detection.md`, `target-watches.md` |
| `docs/architecture/overview.md:118` | moved | `crawl4ai-client.md`, `fetch-outcomes.md`; the search counters are `search` (02) |
| `docs/architecture/overview.md:166` | moved | `schema-extraction.md` |
| `docs/architecture/overview.md:174-176` | moved | `page-cache.md`, `target-watches.md`, records `0220` and `0235`; the persistent corpus is `search` (02) |
| `docs/architecture/pipeline-workflow.md:60-62` | moved | `fetch-outcomes.md`, `page-cache.md`, corrected: the robots step before the cache is skipped when `CRAWL_RESPECT_ROBOTS_TXT` is `false` |
| `docs/architecture/pipeline-workflow.md:64` | moved | `structured-formats.md` |
| `docs/architecture/pipeline-workflow.md:66` | moved | `schema-extraction.md` |
| `docs/architecture/pipeline-workflow.md:68` | moved | `page-cache.md`, `change-detection.md`; validators as in `README.md:424` |
| `docs/architecture/pipeline-workflow.md:70` | moved | `target-watches.md`, `change-detection.md`; shared request limits are `agent-interface` (07) |
| `docs/architecture/pipeline-workflow.md:184-186` | linked | `fetch-outcomes.md`; the search result is `search` (02) |
| `docs/architecture/pipeline-workflow.md:269-270` | linked | `page-cache.md`; the MCP hints are `agent-interface` (07) |
| `docs/architecture/url-identity-and-outcomes.md:5-7` | moved | `page-cache.md` for the cache identity and `fetch-outcomes.md` for the outcomes; the other identities are `search` (02) and `url-safety` (06) |
| `docs/architecture/url-identity-and-outcomes.md:32` | moved | `page-cache.md#cache-key`; `CacheIdentity` is dropped, because only a test uses it |
| `docs/architecture/url-identity-and-outcomes.md:63-69` | moved | `fetch-outcomes.md`, with the meaning of each code; the other stages are `site-crawl` (04) and `agent-interface` (07) |
| `docs/architecture/url-identity-and-outcomes.md:72` | moved | `page-cache.md`, corrected: the cache states are `fresh`, `stale`, `revalidated` and `bypass` |
| `docs/architecture/url-identity-and-outcomes.md:75` | moved | `fetch-outcomes.md` |
| `docs/architecture/configuration-reference.md:45` | moved | `capabilities-and-content-limits.md`, corrected as `README.md:675`; the default is `deployment` (09) |
| `docs/architecture/configuration-reference.md:48-60` | moved | `page-cache.md`, `change-detection.md`; defaults and ranges are `deployment` (09) |
| `docs/architecture/configuration-reference.md:98-107` | moved | `crawl4ai-client.md`; defaults and ranges are `deployment` (09), line 102 is `search` (02) |
| `docs/architecture/configuration-reference.md:162-176` | moved | `schema-extraction.md`; defaults are `deployment` (09) |
| `docs/architecture/configuration-reference.md:291` | moved | `schema-extraction.md`, corrected: both keys need a value; planning is `search` (02) |
| `docs/architecture/security.md:11` | moved | `schema-extraction.md`, records `0214` and `0216` |
| `docs/architecture/security.md:32` | linked | `crawl4ai-client.md` for the single request and the final URL; the policy is `url-safety` (06) |
| `docs/architecture/security.md:123` | linked | `crawl4ai-client.md` for the robots flag; the robots policy is `site-crawl` (04) |
| `docs/architecture/security.md:124` | moved | `page-cache.md`, `cache-maintenance.md`, corrected: deleted text can stay in the file; the volume is `deployment` (09) |
| `docs/architecture/security.md:132` | linked | `fetch-outcomes.md` for the untrusted label; the statement for searches is `search` (02) |
| `docs/architecture/security.md:135` | moved | `target-watches.md`, records `0233` and `0235` |
| `docs/architecture/deployment.md:99-101` | linked | `page-cache.md` for the file; the volume is `deployment` (09) |
| `docs/architecture/deployment.md:108-128` | moved | `cache-maintenance.md`; lines 112-114, on the environment files, and the volume are `deployment` (09) |
| `docs/architecture/deployment.md:304-310` | moved | `structured-formats.md`, `schema-extraction.md` |
| `docs/architecture/dependencies.md:60-61` | linked | `page-cache.md` for SQLite; the dependency list is `deployment` (09), crawl jobs are `site-crawl` (04) |
| `docs/architecture/dependencies.md:104` | moved | `crawl4ai-client.md` |
| `docs/architecture/dependencies.md:108` | moved | `schema-extraction.md`; planning is `search` (02) |

## Decision candidates

Candidates of `research/orchestrator.md` whose implementing path this capability owns.

| Candidate | Record, or the reason for none |
|---|---|
| Crawl4AI is the only target-site route; direct static HTTP rejected | `0200` |
| Partial crawls are tolerated | `0201` |
| One configured crawler identity | `0202` |
| Unsupported capabilities return `unsupported_capability` | `0205` |
| Page cache off by default, keyed by capability and cleaner version | `0220`, `0221` |
| Challenge pages and robots refusals are never cached; a cache hit does not skip safety | `0206`, `0222`, `0223` |
| Absolute retention; reads do not extend it | `0224` for the page cache; crawl jobs are `site-crawl` (04). The source gives no reason for the cache |
| Target watches fail closed and trigger only on an expected-to-desired transition | `0232` |
| Bounded diff with a summary-only result above the cap | `0231` |
| 20-second deadline and 4 process-wide slots for the extraction model | `0218`, reason not recorded |

Choices found in the code that the note does not list: `0203`, `0204`, `0207` to `0217`, `0219`, `0225` to `0230`, `0233`, `0234`.

Shared candidates that touch this capability:

| Candidate | Treatment |
|---|---|
| No queue, vector corpus, scheduler, browser actions or second persistence backend | `0235` records that no watch is scheduled. The queue is `site-crawl` (04) and the corpus is `search` (02) |
| No persistent corpus | `search` (02); `0220` records only the page cache |
| No automatic cross-stage retries | `search` (02), whose pipeline implements it; `fetch-outcomes.md` states that a fetch is not retried |
| Closed reason codes | `agent-interface` (07), owner of `orchestrator/outcome_codes.py`; `fetch-outcomes.md` holds the meaning of the fetch codes |
| At most 4 URLs per fetch | `agent-interface` (07), owner of `thorondor_contracts.py`; the reason is not recorded |
| Separate URL roles; `www` and apex stay distinct | `url-safety` (06); `0221` states it for the cache key |
| `document_id` and exact evidence | `search` (02), by the spec's shared decisions |
| Deadlines cancel the pending work | `agent-interface` (07), owner of `orchestrator/resource_policy.py`; `0201` covers the batch deadline of the client |
| 403 and 429 trigger a cooldown; no stealth | `site-crawl` (04); `0206` records that challenges are not evaded |
| Pipeline stages behind Protocols | `engineering` (10), owner of `orchestrator/interfaces.py` |
| SQLite with one process | `site-crawl` (04), by the spec's shared decisions; `page-cache.md` states that refreshes are ordered within one process |
