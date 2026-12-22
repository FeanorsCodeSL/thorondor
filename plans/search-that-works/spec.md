# Spec: search that works

Evidence, measurements and rejected options are in [investigation.md](investigation.md).

## Problem & Destination

**Problem.** Agents ask Thorondor and get nothing. Search engines refuse it, because its old version is easy to recognize as a program and because it asks them several things at once. Pages it has already read are thrown away because another page was slow. Its components are months old. An interim version on the home server works, but it relies on settings instead of repairs: it does not space out searches, does not rest an engine that refuses, and does not update itself.

**Destination.** An agent on any of the owner's machines asks a question and gets relevant, cited passages, day after day, without the owner repairing it, and without any paid search service. SearXNG keeps itself current; every other update reaches the owner as a proposal.

## User Stories

- **US-01: An answer survives bad pages.** An agent asks a question, and every page that could be read in time takes part in the answer. A page that is slow, broken or very long costs only itself, never the whole answer.
- **US-02: Answers arrive sooner.** A normal question is answered in about 15 seconds, because the slowest step, comparing the parts of long pages, no longer runs one piece after another. The ranking stays the same.
- **US-03: Searches look like a person's.** Each search engine sees one request at a time with a pause between them, even when several agents search at the same moment. Simultaneous questions go to different engines instead of piling up on one.
- **US-04: An engine that refuses gets a rest.** When an engine refuses, Thorondor stops asking it that way for an hour, then six hours, then a day if it keeps refusing. It remembers this after a restart. Meanwhile the other sources answer, and each answer says which engines are resting.
- **US-05: A real browser is the backup.** When the normal sources bring too little, Thorondor opens DuckDuckGo in a real browser, as a person would, and uses what it finds. It may do this while DuckDuckGo refuses the normal way. If the page asks to prove that a person is there, Thorondor stops and lets DuckDuckGo rest completely.
- **US-06: Off-topic answers are thrown away.** Some engines answer with unrelated pages instead of refusing. Thorondor notices and does not spend its reading time on them.
- **US-07: No paid search, ever.** Every search source works without an account, a key or a bill.
- **US-08: Better sources for code and science.** An agent can say that its question is about code or science. The search then also asks sources made for that, such as Stack Overflow, GitHub, arXiv and Wikipedia.
- **US-09: Stack Overflow and GitHub can be read.** An agent gets the question and answers of a Stack Overflow page, and the README of a GitHub project, although the normal pages block programs or hide the text.
- **US-10: Pages open like in a normal browser.** A page that an agent asks for, or that a search found, is opened as a normal browser would and without the site's rules for robots. When an agent maps or crawls a whole site, Thorondor says who it is and obeys those rules.
- **US-11: A failure has a clear reason.** When a page cannot be read, the agent learns why: the site blocked it, its robot rules forbid it, it was too slow, or it was too large.
- **US-12: All agents share one Thorondor.** Every agent session uses the same running service, so the pauses, the rests and the limits hold for all of them together. When the service is busy, a search waits its turn instead of failing.
- **US-13: SearXNG updates itself.** Once a week the newest version is tried beside the running one with real searches. It takes over only when it finds results. If it then fails, the previous version returns. A log says what happened.
- **US-14: Everything else is current, and stays so with the owner's approval.** All dependencies are at their newest versions. After that, new versions arrive once a week as one tested proposal that the owner accepts or refuses. What a program cannot update by itself is listed in the proposal.
- **US-15: It keeps working.** On the home server, Thorondor answers at least 95 of 100 searches over two days, without anyone touching it.

These stories stay in this file: contracts exist only for the configurator ([0907](../../docs/adr/0907-contracts-only-for-the-configurator.md)).

## Architectural & Behavioral Decisions

"New" and "replaces" name the decision record that a ticket writes. A replaced record is deleted and every link to it is updated.

### Reading pages

- `Crawl4aiExtractor.fetch` owns the only deadline of the page stage: `CRAWL_TIMEOUT_S` for the batch. `_typed_fetch_outcomes` in `orchestrator/pipeline.py` adds none, so finished pages are always kept ([0201](../../docs/adr/0201-a-failed-url-does-not-fail-the-batch.md)).
- A URL waits for its slots until the batch deadline. It takes the slot of its host first and the process slot second, so a URL that waits for its host holds no process slot. `ADMISSION_WAIT_S` applies only to whole requests.
- A request carries `page_timeout` in milliseconds: the smaller of `CRAWL_PAGE_TIMEOUT_S` and the remaining batch time minus one second. With less than two seconds left, the URL is not sent.
- A URL that was never sent is `capacity_unavailable`. A URL that was sent and has no answer at the deadline is `upstream_timeout`.
- `MAX_CRAWL_RESPONSE_BYTES` limits the Crawl4AI answer for one URL. The answer for a very long article is up to 27 MB, because it repeats the page in several forms.
- `MAX_CONTENT_BYTES` limits, in UTF-8 bytes, what a known-URL fetch, a site crawl or a crawl job returns for one page: the cleaned Markdown, plus the raw HTML when the caller asked for the capability `raw_html`. Above it the page is `content_too_large`. HTML that Thorondor reads and discards does not count. `robots.txt` and sitemap files keep their own limits. A search does not apply this limit; it cuts ([Splitting pages into passages](#splitting-pages-into-passages)).
- `MAX_RESPONSE_BODY_BYTES` limits only the answers of Thorondor.
- The outcome of a Crawl4AI result is the first row that applies. A status code alone still decides nothing except `429`: a `404` page with text stays `content`.

| Order | Condition | Outcome |
|---|---|---|
| 1 | The final URL fails the URL check | `unsafe_redirect` |
| 2 | Status `429` | `rate_limited` |
| 3 | `error_message` contains `Access denied by robots.txt` | `robots_refused` |
| 4 | `error_message` contains `Blocked by anti-bot protection`, and the reason after it starts with none of `Structural:`, `Near-empty content` and `HTTP 5` | `challenge` |
| 5 | A challenge marker, together with status `403` or `503` or with less than 500 characters of visible text; never for a text file | `challenge` |
| 6 | `success` is `false` and `error_message` contains `Timeout` and `ms exceeded` | `upstream_timeout` |
| 7 | `success` is `false` | `upstream_failure` |
| 8 | The content type is not supported | As today |

- Crawl4AI writes the text of row 4 also for a plain `404` or `503` page with almost no text, which the exceptions leave to row 7.
- Crawl4AI also marks a page as failed only because it has little text: the reason in row 4 then starts with `Structural:` or `Near-empty content`. With a status from 200 to 299 and a content type that is supported text other than HTML (a **text file**, such as a short `robots.txt` or a JSON answer), rows 4, 6 and 7 do not apply and the text is used. An HTML page with such a reason is `upstream_failure`.
- A `robots.txt` that was answered but could not be read, because it is too large, a challenge or a failure, closes the site like one that cannot be reached. An empty file allows everything, as before.
- Crawl4AI runs with the memory limit `CRAWL4AI_MEM_LIMIT`. Without a limit it reads the memory of the host and refuses to open a browser on a busy one.
- New: `0236`, page slots and the batch deadline, replaces `0203`. `0237`, the size limit counts what is returned, replaces `0208`.

### Splitting pages into passages

- `ChunkerClient` cuts the text it sends at the last paragraph break between 100,000 and 200,000 characters, the limit of the chunking service; without one at the last white space, and without that at the limit. The lower bound keeps a long table that follows a short introduction. `stats.pages_shortened` counts these pages.
- The page identity, the comparison of duplicate pages and the check of the returned offsets use the complete cleaned text ([0117](../../docs/adr/0117-only-pages-with-equal-full-text-are-duplicates.md), [0134](../../docs/adr/0134-a-document-id-hashes-the-url-and-the-full-text.md)).
- The chunking service sends embedding batches in parallel, at most `EMBEDDING_CONCURRENCY` at once **for the process**, over one HTTP client that lives as long as the service. The order of the vectors, the model, the request ID on each call and the chunk boundaries do not change.
- `EMBEDDING_TIMEOUT_S` is the time for all batches of one text, the wait for a free place included. A failed batch or the end of this time gives that text the existing fallback (`embedding_degraded`). It is shorter than `CHUNK_TIMEOUT_S`, so the fallback arrives in time.
- `ChunkerClient.chunk` owns the only deadline of the stage, `CHUNK_TIMEOUT_S`. A page whose request times out, breaks off, is refused or gets a malformed answer costs only itself. The method returns the chunks and the number of pages without chunks, which becomes `stats.pages_unchunked`.
- The call fails only when no page has chunks: with `chunker_timeout` when the deadline ended the stage, otherwise with `chunker_unavailable`.
- New: `0423`, parallel batches over one client, replaces `0421`. `0140`, a search keeps the pages it split in time. `0122` keeps its rule for a service that answers for no page.

### Finding pages

Sources are SearXNG engines, asked by name:

| Group | Sources | Asked for | Pause | Allowance |
|---|---|---|---|---|
| Program interface | `mwmbl`, and `keenable` when the operator adds it | Every sub-query | 1 s | `mwmbl` 1,000 in 30 days, `keenable` 1,000 in an hour |
| Engine | `duckduckgo`, `yahoo`, `seznam` | Every sub-query: the two that are free and were asked least recently | 10 s plus up to 4 s at random | None known |
| Topic `code` | `stackoverflow`, `github`, `mdn` | A search with `topic` `code` | 6 s | `stackoverflow` 300 in a day |
| Topic `science` | `arxiv`, `wikipedia` | A search with `topic` `science` | 3 s | None known |

- The pause runs from the end of one request to a provider to the start of the next, and has the length of the source that asked last. `duckduckgo` and the browser backup are two sources of one provider. Every other source is its own provider.
- **Schedule.** `SourceSchedule` in the new `orchestrator/source_schedule.py` decides which sources a sub-query asks. A source is free when no request to its provider is open, the pause is over, it is not resting and its allowance is not used up.
- **Shared state.** The schedule keeps its state in `DISCOVERY_STATE_PATH`, an SQLite database, and reserves a source inside one write transaction. So the running service, the update check and a restarted service never ask one provider at the same time. It holds for each source: the open reservation and when it expires, the end of the last request, the end of the rest, the refusals in a row, the other failures in a row, and the requests in the allowance period. An unreadable database is replaced by an empty one with a warning. When it cannot be written, the state is kept in memory with a warning.
- **One stage deadline.** `DISCOVERY_TIMEOUT_S` covers all steps of a search:
  1. Each sub-query asks its free sources at once. It waits when none is free, and for at most one pause when no engine is free but one will be.
  2. With too few URLs, the caller's query goes to the two next free engines, without those that already got exactly this query in step 1.
  3. With still too few, the browser backup is asked once.

  While the browser backup is available, steps 1 and 2 end 10 seconds before the deadline, and are skipped when no source can become free by then. Results already obtained are always kept.
- **Too few** means fewer than five different URLs, or fewer than `max_urls` when that is smaller, counted after the URL check, the domain lists and the domains of the request.
- **No source.** When every source rests, or `/config` lists none of them, and the browser backup brings nothing, the answer is empty with `stats.discovery_status` `unavailable` and the reason `search_provider_unavailable`, so the caller still sees `stats.resting_engines`.
- **Only known names.** One step for one sub-query is one SearXNG request with the parameter `engines`. **SearXNG asks every general engine when a name is unknown to it.** The client therefore reads `GET /config` before every request, which takes a millisecond, and asks only for names listed there. It never sends an empty list. A configured source that is missing is logged once as `discovery_source_missing`. Results of an engine that was not asked are dropped.
- With `freshness`, only sources whose `/config` entry has `time_range_support` are asked, because SearXNG skips the others without saying so. Today these are `duckduckgo` and `yahoo`.
- **Refusal.** A reason that contains `CAPTCHA`, `too many requests` or `access denied` is a refusal. The source rests for the first value of `DISCOVERY_REST_S`, then the second, then the third for every further refusal in a row. Three other failures in a row, except timeouts, count as one refusal. An answer without a failure resets both counts, also when it has no results.
- SearXNG's own pauses are off: every key of `suspended_times`, `ban_time_on_fail` and `max_ban_time_on_fail` is `0`. Only Thorondor decides how long a source rests.
- **Off topic.** The results of a source are those that list it as a contributing engine, in its own order. The words of a sub-query with four or more letters are compared, without case and accents, with title, snippet and URL of the first ten. Fewer than two matching results out of at least five make the answer off topic: a result that no other source contributed is dropped, and the source is listed in `stats.unresponsive_engines` with the reason `off_topic`. The check does nothing when the sub-query has no such word, or when it would drop every source that was asked.
- **Site map.** Its `site:` search uses step 1 only, without the off-topic check.
- **Log.** Every request to a source writes one line `discovery_request` with `sources`, `started_at`, `query_hash` and `elapsed_ms`, which `JsonFormatter` copies ([0621](../../docs/adr/0621-logs-are-json-with-listed-fields-and-a-hashed-query.md)).
- `stats.resting_engines` lists each resting source with `engine` and `rest_ends_at`. A source that rests and was not asked does not make `stats.discovery_status` `degraded`.
- `searxng/settings.yml` keeps exactly the sources of the table. `search.default_lang` and `ui.default_locale` are `en`, `general.contact_url` is the address of the repository, and `wikipedia` is the full-text search of the `mediawiki` engine, because the engine of that name finds nothing for a question.
- No source needs a key. `keenable` works without one, but its terms contradict each other: the service offers keyless use to programs, and the terms allow personal use only and let it keep queries and addresses. It is therefore the operator's choice, like a source with a key ([0103](../../docs/adr/0103-api-backed-engines-are-the-operators-choice.md)).
- New: `0141`, these sources, replaces `0102`. `0142`, spaced requests and growing rests in one shared state. `0143`, off-topic answers are dropped. `0145`, the caller names the topic.

### Browser backup

- `BrowserDiscovery` in the new `orchestrator/clients/browser_discovery.py` opens `https://duckduckgo.com/?ia=web&q=<query>` through the Crawl4AI client with the identity of a requested page, lets the page settle for two seconds, and reads the result links with `HTMLParser`. It adds `df` for `freshness`.
- It is the source `duckduckgo-browser`, with a pause of 30 seconds. A refusal of the source `duckduckgo` does not rest it: a real browser got answers while the normal way was refused. A refusal of the browser, which is the outcome `challenge` or `rate_limited`, rests both. Its other failures, a refusal by the Crawl4AI service itself included, count for the browser alone. Thorondor never answers a challenge.
- Only results of the web are read, no advertisement and no link to DuckDuckGo itself. A page that asks for a proof counts as `challenge`, also when Crawl4AI reports it as content. A page without the area of the results is the failure `malformed_response`; an area without results is an empty answer.
- While the backup can be asked, step 2 leaves out the engines of its provider, because the same engine would get the same question twice. The time kept for the backup is ten seconds, or a third of `DISCOVERY_TIMEOUT_S` when that is less.
- The marks that DuckDuckGo reads as a command, such as `!g` or a leading `\`, are left out of the question, because they send the browser to another site.
- The operator's domain lists decide about its results, not about the result page itself.
- For the off-topic check, the sources that were asked are all those that got the same question in this search.
- Results pass the same URL check and off-topic check as all others, with rank scores ([0111](../../docs/adr/0111-a-missing-score-becomes-a-rank-score.md)).
- When SearXNG does not answer, the browser backup is still asked. The search fails with `discovery` unavailable only when that brings nothing either.
- `DISCOVERY_BROWSER_BACKUP_ENABLED=false` turns it off.
- New: `0144`, engines are reached through SearXNG and one of them also through the browser, replaces `0104`. `0103` and `0122` lose the statement that SearXNG is the only way.

### Identity

- `ContentExtractor.fetch` takes `FetchOptions` from `orchestrator/types.py` with `identity`, `settle_s` and `allow_site_api`. `identity` is required and is `REQUESTED_PAGE` or `SITE_CRAWLER`.
- `REQUESTED_PAGE`: pages of a search and of a known-URL fetch, and the browser backup. The request names no user agent, so Crawl4AI sends its default, which is the name of an ordinary Chrome, and `check_robots_txt` is `false`.
- `SITE_CRAWLER`: site map, site crawl, crawl jobs, and the `robots.txt` and sitemap files they read. The request keeps `CRAWLER_USER_AGENT`, and `check_robots_txt` follows `CRAWL_RESPECT_ROBOTS_TXT`. With `true`, the default, Crawl4AI refuses a forbidden page, the first one included, before it opens it. The robots policy of the site crawl stays as it is.
- `CRAWL_RESPECT_ROBOTS_TXT` no longer affects a requested page, and the page cache reads no robots rules for one. Its URL check stays.
- This is the owner's access policy for single pages. It is not what ended the refusals of the search engines.
- `settle_s` is sent as `delay_before_return_html` and comes out of the time of the page: `page_timeout` is the smaller of `CRAWL_PAGE_TIMEOUT_S` and the remaining batch time minus `settle_s` minus one second, and a URL with less than two seconds plus `settle_s` left is not sent.
- No proxy pool, no solving of challenges, and no user agent that Thorondor makes up, rotates or takes from a caller.
- New: `0238`, two identities, replaces `0202` and `0204`. `0222` loses its robots part.

### Topics and machine-readable addresses

- `SearchRequest.topic` is `general` (default), `code` or `science`, an additive field of REST and MCP.
- `orchestrator/site_addresses.py`, new, maps a requested page to an address that a program may read, and turns the answer into a page:

| Requested page | Read instead | Result |
|---|---|---|
| `/questions/<id>`, `/q/<id>`, `/a/<id>` on Stack Overflow, Super User, Server Fault, Ask Ubuntu, MathOverflow or a `*.stackexchange.com` site | Stack Exchange API `2.3`: `/questions/<id>` with its answers; for `/a/<id>` first `/answers/<id>`, which names the question | The question, then up to five answers: the one the address names, the accepted one, then by votes |
| `https://github.com/<owner>/<repository>` | GitHub API `repos/<owner>/<repository>/readme` | The README |

- At most two such requests are made for one page, one attempt each, inside the slots and the deadline of the page. They get at most half of the time the page has left, so the normal page can still be read.
- The site parameter comes from a fixed table of hosts, each also with `www.`; another host, another port and an address with credentials are not mapped. `/questions/<id>/<slug>/<answer id>` and a question address with a numeric fragment name an answer too. The second number of `/q/<id>/<n>` and `/a/<id>/<n>` names a user and is ignored.
- The address is used only for `REQUESTED_PAGE`, and only when the caller asks for the text: no `raw_html`, no structured format and no target watch.
- **URL rules.** The requested URL, the address read instead and the final URL each pass the URL check and the operator's domain lists. When the lists refuse the address, the normal page is read.
- The page has the Markdown built from the answer and no HTML, so the page cleaner leaves it as it is. `requested_url`, `final_url` and the citation are the requested address, unchanged. `retrieval_method` is `site_api`.
- When the address fails or its free allowance is used up, the normal page is read as usual.
- New: `0239`, some sites are read at their machine-readable address.

### One service for all agents

- `main()` in `orchestrator/mcp_server.py` stops running its own pipeline. It runs the relay of `thorondor_cli/mcp_proxy.py` against the service in the same container. The command that agents use today keeps working without a change.
- The orchestrator image gets `thorondor_cli/__init__.py` and `thorondor_cli/mcp_proxy.py`, and nothing else of that package.
- The restriction to `CRAWL_JOBS_ENABLED=false` for this route ends.
- A search, fetch, map or crawl over its limit waits up to `ADMISSION_WAIT_S` for its turn. The relay waits for the route deadline plus this time plus ten seconds, so it never gives up on a request that the service still accepts.
- `SEARCH_ROUTE_DEADLINE_S` covers the sum of the stage deadlines.
- New: `0630`, one process serves every agent, replaces `0619`.

### Updates

- **SearXNG.** `docker-compose.yml` reads the image from `THORONDOR_SEARXNG_IMAGE`, as the other two stacks do. `scripts/update-searxng.sh`:
  1. pulls `searxng/searxng:latest`, takes its digest and stops when it is the running one;
  2. starts it beside the running one, on the same networks and without its service name, with a read-only copy of the configuration;
  3. runs `python -m orchestrator.discovery_check --searxng-url <candidate>` in the orchestrator container;
  4. writes the digest to the env file, recreates the service and runs `python -m orchestrator.discovery_check --service`;
  5. on a failure restores the previous digest, recreates the service and runs the service check again;
  6. removes the candidate, keeps the previous image and appends one line with the result of each check to its log.
- **Candidate check.** It asks each configured program interface and engine that is not resting one fixed question, through the shared schedule. A source passes with at least five results of which at least two match the question, without the exceptions of the off-topic rule. The candidate is accepted when at least two sources and at least half of those asked pass. With fewer than two sources to ask, nothing changes and the next run tries again.
- **Service check.** One fixed question through `POST /v1/search` of the running service returns at least one passage, with a result from SearXNG.
- The script exits `0` when it updated or had nothing to do, `1` when it refused or restored a version and the service check passes, and `2` when it could not run or the restored version fails its check. Only one run is possible at a time. `DOCKER` names the Docker command, for a host that needs a prefix. The operator's scheduler starts it once a week; no container gets access to the Docker socket.
- **Everything else.** `scripts/propose_updates.py` raises the direct Python pins, resolves the four service locks and `uv.lock` again for Python 3.13 on Linux, and replaces every copy of the digests of the Python base image, Crawl4AI, Text Embeddings Inference, llama.cpp and the repository's SearXNG default. It writes the text of the proposal:
  - each change, and the test result;
  - for each changed image, the facts of [upstream components](../../docs/specification/deployment/upstream-components.md) and [THIRD-PARTY-NOTICES.md](../../THIRD-PARTY-NOTICES.md) that have to be confirmed before it is accepted;
  - newer versions of the GitHub Actions and of the MCP conformance tools, which it does not change: a workflow may not edit workflow files, and the conformance profile needs work by hand.
- `.github/workflows/propose-updates.yml` runs the script and the Gate 1 suites on a base branch, and opens or refreshes one Draft pull request to it. The base is `dev` for the weekly and the manual start, and the pushed branch for a push to `test/update-proposal`. Without a change it succeeds and opens nothing. It never merges. GitHub starts the weekly and the manual run only from the default branch, so they begin when `dev` is next merged into `main`.
- New: `0815`, a deployment updates SearXNG itself; `0800` gets that one exception. `0912`, other updates are proposed weekly.

### Settings

Every key is explicit in the environment template of its row, its copy under `thorondor_cli/templates/`, the Compose files that pass it and [configuration.md](../../docs/specification/deployment/configuration.md) ([0802](../../docs/adr/0802-explicit-environment-keys.md)). The template is `.env.example` when the row names none.

| Key | Default | Ticket |
|---|---|---|
| `CRAWL_PAGE_TIMEOUT_S` | `15` | 02 |
| `MAX_CRAWL_RESPONSE_BYTES` | `40000000` | 02 |
| `CRAWL4AI_MEM_LIMIT` | `3g` | 02 |
| `CRAWL_CONCURRENCY` | `12` instead of `4` | 02 |
| `CRAWL_PER_HOST_CONCURRENCY` | `3` instead of `1` | 02 |
| `CRAWL_TIMEOUT_S` | `25` instead of `15` | 02 |
| `EMBEDDING_CONCURRENCY` | `16`; `1` in `.env.llamacpp.example` | 03 |
| `EMBEDDING_TIMEOUT_S` | `30` instead of `60` | 03 |
| `ADMISSION_WAIT_S` | `30` instead of `0.05` | 04 |
| `SEARCH_ROUTE_DEADLINE_S` | `150` instead of `120` | 04 |
| `DISCOVERY_TIMEOUT_S` | `30` instead of `20` | 05 |
| `DISCOVERY_OPEN_SOURCES` | `mwmbl` | 05 |
| `DISCOVERY_ENGINES` | `duckduckgo,yahoo,seznam` | 05 |
| `DISCOVERY_ENGINE_PAUSE_S` | `10` | 05 |
| `DISCOVERY_REST_S` | `3600,21600,86400` | 05 |
| `DISCOVERY_STATE_PATH` | `/var/lib/thorondor/discovery-state.sqlite3` | 05 |
| `DISCOVERY_BROWSER_BACKUP_ENABLED` | `true` | 07 |
| `THORONDOR_SEARXNG_IMAGE` | The digest of ticket 05, now also read by the base stack | 05, 10 |

### What does not change

The reranker and the embedding model and their hosted provider; the REST routes, the four tools and every existing field; the network isolation and the hardening of Crawl4AI; the page cache and crawl jobs, which stay off by default.

## Story Verification Matrix

**KB** means `python scripts/docs/check_knowledge_base.py` exits `0`. Live checks run on the home server as [Live checks](#live-checks) describes. **I** marks a check that runs on the integration branch, because it needs several tickets. A **good answer** has at least five passages, `stats.reranked` `true` and `stats.embedding_degraded` `false`.

| Story ID | Automated Tests (Happy Path + Edge Cases) | Live User-Perspective E2E Check |
| --- | --- | --- |
| `US-01` | Three fast pages and one that never ends give three pages and one `upstream_timeout`. Twelve pages with four slots are all read. Two pages of one host with one host slot are both read. A page that never got a slot is `capacity_unavailable`. A 5 MB HTML page with 50 KB of text is accepted by a fetch; one with 300 KB of text is `content_too_large`. A text over 200,000 characters is cut at a paragraph and counted; two pages that differ only after the cut stay two pages with two identities. Of four pages, one that times out, one refused with `500` and one with a malformed answer leave the passages of the fourth; when none is left, the call fails with the reason. KB | **I** `web_search` with `query` `World War II causes and course of the war` and `domains` `["en.wikipedia.org"]`: `stats.urls_crawled_ok` is at least 4 of 5, no page is `content_too_large`, `stats.pages_unchunked` is `0`, and passages return |
| `US-02` | With a limit of four, three simultaneous requests of ten batches each never have more than four calls open, and each gets its vectors in input order with its own request ID. A failing batch, and one that outlasts the time for a text, give `embedding_degraded` for that text only. Vectors and golden chunk boundaries are equal with a limit of one and of four. KB | **I** The ten [fixed questions](#fixed-questions), one after another, all give good answers: the median is at most 15 s and none takes over 30 s |
| `US-03` | With a fake clock: three sub-queries at once never give two open requests to one provider, and requests to one provider keep its pause. Two processes on one state file behave the same. Sub-queries at the same moment get different engines. With no free source, the sub-query waits for the first one. A source name missing in `/config`, also one that disappears between two searches, is never sent. A used-up allowance takes the source out until the period ends. KB | Three searches at the same moment all give good answers. In the `discovery_request` lines, no two requests to one engine are open together or closer than ten seconds. **I** The same from three agent sessions |
| `US-04` | A CAPTCHA starts a rest of one hour, the second in a row six hours, the third and fourth a day. An answer resets the count. A timeout starts none. Two other failures, a restart and a third failure start a rest. A new process with the same state keeps the rest. A damaged state file starts empty with a warning. A resting source that was not asked leaves the status `ok`. KB | Write a rest for `yahoo` into the state, restart the service and search: a good answer returns, `stats.resting_engines` names `yahoo` with its end, and no `discovery_request` line names it |
| `US-05` | A stored DuckDuckGo result page gives its links, titles and snippets. Enough results mean no browser request. Too few give exactly one. With every other source resting, or SearXNG stopped, it is asked at once. A slow first step leaves it ten seconds, and the results of that step stay. A refusal of `duckduckgo` does not rest it, and the pause between the two holds. A challenge page gives no result, no second request, and a rest for both. Turned off, it is never asked. KB | Write a rest for every other source into the state and search: passages return, and `stats.engine_contributions` names only `duckduckgo-browser` |
| `US-06` | Ten results without a word of the question are dropped with the reason `off_topic`. A URL that a second source also contributed stays. A question without long words, and one where every source looks off topic, keep all results. Accents do not matter. KB | Fixed questions 9 and 10 each cite at least three pages whose passages contain a word of their last column |
| `US-07` | The shipped SearXNG settings contain exactly the sources of the table and `keenable`, and no key. The default configuration has empty search keys, and the schedule builds from it. KB | A search in a stack with every search key empty returns a good answer |
| `US-08` | `topic` `code` asks the code sources as well, `science` the science sources, no topic neither, seen in the request that reaches SearXNG. REST refuses an unknown topic with `422`, and MCP with its argument error. Both tool servers have the same signature. A request without `topic` gives the same request as before. KB | `web_search` with `topic` `code` and "python asyncio cancel task group" names `stackoverflow`, `github` or `mdn` in `stats.engine_contributions`; with `topic` `science` and "how do heat pumps work in cold climates" it names `arxiv` or `wikipedia` |
| `US-09` | Question, short and answer addresses of the sites map to the API; a user page and a tag page do not. Stored API answers give the question and up to five answers in the given order. A deleted question, a used-up allowance and a repository without a README fall back to the normal page. A look-alike host is not mapped. An operator list that refuses the API host, a redirect to an unsafe address, and a request for raw HTML, tables or a target watch use the normal page or fail as today. KB | `web_fetch` of the Stack Overflow question 231767 and of `https://github.com/searxng/searxng` returns `content` with `retrieval_method` `site_api`, the answers and the README, and the normal addresses. A `web_search` limited to `stackoverflow.com` cites the normal address of a question |
| `US-10` | A fetch and a search send no user agent and no robots check. A site map, a site crawl, a crawl job and their `robots.txt` send the crawler's name and the robots check. A stored page is still checked against the URL rules. KB | `web_fetch` of `https://httpbin.org/user-agent` shows a browser and `web_crawl` of it shows `ThorondorBot`. `https://httpbin.org/deny`, which that site closes to robots, is `content` with `web_fetch` and `robots_refused` with `web_crawl` |
| `US-11` | One stored Crawl4AI answer for each row of the outcome table, and for the exceptions of row 4. A normal article that contains the word "captcha" is `content`. A short page with it is `challenge`. The sent `page_timeout` is in milliseconds. KB | `web_fetch` of `https://httpbin.org/status/429` is `rate_limited`, of `https://httpbin.org/status/404` `upstream_failure` with status 404, and of `http://example.com:81/`, which never answers, `upstream_timeout`; `web_crawl` of `https://httpbin.org/deny` is `robots_refused` |
| `US-12` | The stdio server sends each tool to the local service and starts no pipeline of its own. A stopped service gives `thorondor_unreachable`. The image contains only the two files of the command package. A fifth search waits and then runs, and the relay still accepts an answer that arrives after the wait and the full route time. KB | Two agent sessions with today's command call `web_fetch` at once. The log of the one service has both calls, and no second pipeline process exists in the container. **I** The same with `web_search` |
| `US-13` | The check accepts two of three sources and refuses one of three, zero, and off-topic answers; with one source to ask it changes nothing. With a fake Docker command: the same digest does nothing; a refused candidate changes nothing; a new version that fails after the change restores the old digest and checks it; the candidate is removed in every case; a second run at the same time stops. KB | Run the script with the August image as the running version: it changes to the newest, and a search works. Go back to the August image and run it with a source list that matches no engine: the version stays and the log says why |
| `US-14` | Every pin is at the newest version of the day of the ticket, or the ticket names the reason. The three suites, both release guards and the lock check pass. The proposal script, run on a copy with old pins, changes every copy of a digest, keeps the locks consistent, lists what it cannot change, and does nothing on a second run. KB | A push to the branch `test/update-proposal`, which holds one old Python pin and one old digest, opens one Draft pull request to that branch with the test result. A second push refreshes the same one. A push without old pins opens none |
| `US-15` | The endurance summary counts answers, empty answers, failures, missed searches and times correctly on a stored log. KB | 48 hours on the home server: 96 starts, one every 30 minutes, of which every twelfth is three searches at once, together 112 searches that rotate through the fixed questions. At least 107 are answered with five or more passages, a missed search counts as a failure, and the median is at most 15 s |

### Live checks

- The owner's workstation runs no container for this effort. Each live check copies the ticket's worktree to a new folder on the home server and starts the stack with `COMPOSE_PROJECT_NAME=thorondor-verify` and a free port on the loopback address.
- The stack uses the hosted model keys of the server's own env file, read there. They are never printed, copied off the server or committed. A Compose file that adds `egress` to the chunking service gives it the way to the hosted model ([your own endpoints](../../docs/specification/deployment/model-servers.md#your-own-endpoints)). A check of the chunking service alone calls it from inside the orchestrator container.
- Only one verification stack runs at a time, because its browser needs up to 3 GB. The implementer or verifier that needs it waits.
- At most ten live searches for one ticket and twenty on the integration branch, with Google never among the sources. The interim version keeps serving the agents.
- A check writes a rest into the state with the Python of the orchestrator container.
- After the check, `docker compose down --volumes` for `thorondor-verify` and removal of the folder.
- The endurance check runs on the delivered deployment, not in a verification stack.

### Fixed questions

A page is on topic when its cited passages contain a word of the last column.

| # | Question | Words |
|---|---|---|
| 1 | PostgreSQL 18 asynchronous I/O performance benchmarks | `io_method`, `asynchronous` |
| 2 | how does Raft leader election avoid split votes | `election`, `timeout` |
| 3 | Playwright vs Selenium flaky tests | `Playwright`, `Selenium` |
| 4 | python asyncio cancel task group | `TaskGroup`, `cancel` |
| 5 | difference between zfs snapshot and clone | `snapshot`, `clone` |
| 6 | how to renew a Spanish passport from abroad | `passport`, `consulate` |
| 7 | best time to visit Kyoto for autumn leaves | `Kyoto` |
| 8 | how do heat pumps work in cold climates | `heat pump` |
| 9 | recetas tradicionales de cocido madrileño | `cocido` |
| 10 | horario del museo del Prado | `Prado` |

## Out of Scope

- Paid search services, Google, solving challenges, proxy pools and other ways around an access control.
- Another embedding or ranking model, or moving them to the server's graphics card.
- Reading pages with plain HTTP before the browser. The browser reads 14 of 16 test pages in 13 seconds, and a second way out to the web would need its own protection.
- The unused egress proxy. [Its removal](../retained-proxy-removal/investigation.md) no longer waits for this effort and stays a plan of its own.
- PDF text, a `language` field for searches, a status page for engines, and a new release of the published images.
- The open findings of [the documentation effort](../documentation-findings/investigation.md) that no ticket below names.

## Tickets

| Wave | Ticket | Blocked by |
|---|---|---|
| 1 | 01, 02, 03, 04 | None |
| 2 | 05, 06 | 02 |
| 2 | 11 | 01 |
| 3 | 07 | 05, 06 |
| 3 | 08 | 04, 05 |
| 3 | 09 | 06 |
| 3 | 10 | 05 |
| 4 | 12 | All others |

Rules for every ticket:

- Gate 1 is the list in [verify.md](../../docs/agents/verify.md#gate-1-deterministic-checks-reference) with **both** release guards. They render Compose files and start no container, so they run on the workstation. Gate 2 is the live check of the ticket's stories without the parts marked **I**, which run when tickets 01 to 11 are merged into it.
- `.env.example`, the templates, the Compose files, `orchestrator/settings.py` and `configuration.md` are shared. A ticket changes the lines of its own keys and adds a new key directly below the existing key with the longest common prefix. It changes no unrelated line. Copies under `thorondor_cli/` change in the same commit.
- Decision records use the numbers given here. The ticket that writes one adds its line to `docs/adr/README.md` and to the `Architectural decisions` of the capability. Two tickets that add lines at the same place keep both.
- `orchestrator/tests/golden/search-response-schema.json` changes with every new field of `stats`. After a merge it is written again from the merged models, never merged by hand.
- Tests cite no story identifier. A new source file gets its rows in `docs/specification/implementation.md` and `docs/REPO_NAVIGATION_MAP.md`.
- This repository is public: no host name, address, user name or path of the owner's machines in a file, issue or pull request.

Paths in "Documents to update" are relative to `docs/specification/` unless they start with `docs/` or name a file of the repository root.

### Ticket 01: current dependencies

- **Scope:** raise `fastapi`, `uvicorn`, `httpx`, `pydantic`, `mcp`, `trafilatura`, `idna`, `numpy` and the development tools to the newest versions in `pyproject.toml` and the four `requirements*.txt`; resolve the four locks and `uv.lock` again; change the digests of the Python base image (3.13), Text Embeddings Inference and llama.cpp in every copy; update the pinned GitHub Actions, `tools/mcp-conformance`, and the pins in `orchestrator/mcp_conformance_profile.py` with their tests; adapt code and tests to changed interfaces without changing behavior. SearXNG belongs to 05 and Crawl4AI to 02.
- **Stories:** US-14 (current versions).
- **Contract:** the first two sentences of the US-14 row; the MCP conformance profile passes. Live: `/health` and one `web_fetch` in the verification stack, and one chunk request against the new llama.cpp embedding server, started there with `docker-compose.llamacpp.yml`.
- **Documents to update:** `deployment/upstream-components.md`, `deployment/images-and-releases.md`, `agent-interface/mcp-conformance.md`, `references.md`; `THIRD-PARTY-NOTICES.md` where a license, origin or component changes.

### Ticket 02: finished pages are kept

- **Scope:** [Reading pages](#reading-pages) in `orchestrator/clients/crawl4ai_client.py` and `_typed_fetch_outcomes`; one shared size check in `orchestrator/fetch_pipeline.py` for fetch, crawl and jobs; Crawl4AI `0.9.6` at `sha256:4603d7c4d69769673dfa1214fa9abbcac2a874d4d9af07d784782af528b65c68` in every copy; the memory limit in the three Compose files and as a rule of `scripts/check_compose_egress.py`.
- **Stories:** US-01 (reading), US-11.
- **Contract:** the US-11 row and the first five sentences of the US-01 row. `orchestrator/tests/test_upstream_contracts.py` holds the stored 0.9.6 answers.
- **Documents to update:** `page-fetch/README.md`, `page-fetch/crawl4ai-client.md`, `page-fetch/fetch-outcomes.md`, `page-fetch/capabilities-and-content-limits.md`, `search/degraded-modes.md`, `agent-interface/request-limits.md`, `url-safety/compose-egress-check.md`, `deployment/compose-stacks.md`, `deployment/configuration.md`, `deployment/upstream-components.md`, `THIRD-PARTY-NOTICES.md`, `docs/adr/0236-*.md`, `docs/adr/0237-*.md`.

### Ticket 03: passages without the queue

- **Scope:** [Splitting pages into passages](#splitting-pages-into-passages) in `semantic-chunking-service/chunking/embedding_function.py`, `app.py` and its settings, `orchestrator/clients/chunker_client.py`, `orchestrator/interfaces.py` and `orchestrator/fakes.py` for the new result, `_chunk_pages` in `orchestrator/pipeline.py`, and `stats.pages_shortened` and `stats.pages_unchunked` in `orchestrator/models.py`.
- **Stories:** US-01 (splitting), US-02.
- **Contract:** the US-02 row and the last two sentences of the US-01 row. Live: one text of at least 500 segments through `POST /chunk` with the hosted model takes at most 10 s and is not `embedding_degraded`.
- **Documents to update:** `chunking/README.md`, `chunking/embedding-requests.md`, `chunking/fallbacks.md`, `search/degraded-modes.md`, `agent-interface/search-response.md`, `deployment/configuration.md`, `docs/agents/verify.md` (the start of the chunking service alone), `docs/adr/0423-*.md`, `docs/adr/0140-*.md`.

### Ticket 04: one service for all agents

- **Scope:** [One service for all agents](#one-service-for-all-agents) in `orchestrator/mcp_server.py`, `thorondor_cli/mcp_proxy.py`, `thorondor_contracts.py` and `orchestrator/Dockerfile`.
- **Stories:** US-12.
- **Contract:** the US-12 row.
- **Documents to update:** `agent-interface/README.md`, `agent-interface/stdio-routes.md`, `agent-interface/request-limits.md`, `agent-interface/mcp-tools.md`, `agent-interface/logging-and-request-ids.md`, `site-crawl/README.md`, `site-crawl/job-storage-and-recovery.md`, `deployment/configuration.md`, `GLOSSARY.md` (the term In-process server goes), `docs/adr/0630-*.md`.

### Ticket 05: paced sources that rest

- **Scope:** [Finding pages](#finding-pages) with the complete table: `orchestrator/source_schedule.py`; `orchestrator/clients/searxng_client.py`; the discovery stage, moved from `orchestrator/pipeline.py` to the new `orchestrator/discovery_stage.py`, which takes the topic and an optional backup source as arguments; `orchestrator/site_pipeline.py`; `orchestrator/interfaces.py` and `orchestrator/fakes.py`; `stats.resting_engines` in `orchestrator/models.py`; the new fields in `orchestrator/observability.py`; `searxng/settings.yml` and its copy; SearXNG `2026.12.22-3d7dbb6a3` at `sha256:56b2e6d3c3d1ba7dc91d85404a84fadf9138e7ccb88bdd55571f2840390354e6` in every copy. The schedule takes its clock, its random source and its sleep as arguments.
- **Stories:** US-03, US-04, US-06, US-07.
- **Contract:** those four rows.
- **Documents to update:** `search/README.md`, `search/discovery-and-engines.md`, `search/degraded-modes.md`, `search/query-planning.md`, `search/response-assembly.md`, `site-crawl/site-map.md`, `agent-interface/README.md`, `agent-interface/search-response.md`, `agent-interface/logging-and-request-ids.md`, `deployment/README.md`, `deployment/compose-stacks.md`, `deployment/configuration.md`, `deployment/upstream-components.md`, `implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `GLOSSARY.md` (new: source, rest; changed: sub-query, discovery, unresponsive engine), `docs/adr/0103-*.md`, `docs/adr/0141-*.md`, `docs/adr/0142-*.md`, `docs/adr/0143-*.md`, `docs/adr/0145-*.md`.

### Ticket 06: two identities

- **Scope:** [Identity](#identity) with `FetchOptions` in `orchestrator/types.py`, `orchestrator/interfaces.py`, `orchestrator/clients/crawl4ai_client.py` (identity and settle time), `orchestrator/pipeline.py`, `orchestrator/fetch_pipeline.py`, `orchestrator/site_pipeline.py` and `orchestrator/fakes.py`. `allow_site_api` has no effect until ticket 09.
- **Stories:** US-10.
- **Contract:** the US-10 row. `test_cache_hit_never_bypasses_current_robots_policy` is replaced by the test that a stored page is still checked against the URL rules.
- **Documents to update:** `page-fetch/README.md`, `page-fetch/crawl4ai-client.md`, `page-fetch/page-cache.md`, `page-fetch/fetch-outcomes.md`, `site-crawl/robots-policy.md`, `url-safety/address-policy.md`, `deployment/configuration.md`, `deployment/troubleshooting.md`, `GLOSSARY.md` (new: requested page, site crawler), `docs/adr/0222-*.md`, `docs/adr/0238-*.md`.

### Ticket 07: browser backup

- **Scope:** [Browser backup](#browser-backup) in `orchestrator/clients/browser_discovery.py`, its construction in `build_deps_from_settings`, its source in `orchestrator/source_schedule.py`, and a stored result page and a stored challenge page under `orchestrator/tests/fixtures/`.
- **Stories:** US-05.
- **Contract:** the US-05 row.
- **Documents to update:** `search/browser-backup.md` (new), `search/README.md`, `search/degraded-modes.md`, `agent-interface/search-response.md`, `deployment/configuration.md`, `implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/adr/0103-*.md`, `docs/adr/0122-*.md`, `docs/adr/0144-*.md`.

### Ticket 08: topics

- **Scope:** the field `topic` in `orchestrator/models.py`, `orchestrator/mcp_server.py`, `thorondor_cli/mcp_proxy.py`, `thorondor_contracts.py`, the one call in `orchestrator/pipeline.py` that passes it to the discovery stage, and the stored request contracts of the tests.
- **Stories:** US-08.
- **Contract:** the US-08 row.
- **Documents to update:** `agent-interface/README.md`, `agent-interface/request-fields.md`, `agent-interface/mcp-tools.md`, `.agents/skills/thorondor-web-search/SKILL.md`.

### Ticket 09: Stack Overflow and GitHub

- **Scope:** `orchestrator/site_addresses.py`, its use in `orchestrator/clients/crawl4ai_client.py` and the value of `allow_site_api` in `orchestrator/pipeline.py` and `orchestrator/fetch_pipeline.py`, and stored API answers under `orchestrator/tests/fixtures/`.
- **Stories:** US-09.
- **Contract:** the US-09 row.
- **Documents to update:** `page-fetch/README.md`, `page-fetch/crawl4ai-client.md`, `page-fetch/capabilities-and-content-limits.md`, `search/response-assembly.md`, `search/evidence-identity.md`, `url-safety/address-policy.md`, `url-safety/final-url-check.md`, `url-safety/domain-lists.md`, `agent-interface/fetch-response.md`, `implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/adr/0239-*.md`.

### Ticket 10: SearXNG updates itself

- **Scope:** the SearXNG part of [Updates](#updates): `scripts/update-searxng.sh`, `orchestrator/discovery_check.py`, `THORONDOR_SEARXNG_IMAGE` in `docker-compose.yml`, and in both release guards the rule that `.env.example` pins it by digest.
- **Stories:** US-13.
- **Contract:** the US-13 row, with the script tests in `thorondor_cli/tests/test_update_searxng.py`, skipped where no `sh` exists.
- **Documents to update:** `deployment/README.md`, `deployment/upgrades.md`, `deployment/images-and-releases.md`, `deployment/compose-stacks.md`, `deployment/configuration.md`, `engineering/README.md`, `engineering/quality-checks.md`, `implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/adr/0800-*.md`, `docs/adr/0815-*.md`.

### Ticket 11: weekly update proposals

- **Scope:** the second part of [Updates](#updates): `scripts/propose_updates.py`, `.github/workflows/propose-updates.yml`, and tests of the script in `thorondor_cli/tests/`.
- **Stories:** US-14 (later updates).
- **Contract:** the last sentence of the automated US-14 checks and its live check. The live check needs the repository setting that lets workflows open pull requests. It ends with closing the test pull request and deleting the branch `test/update-proposal`.
- **Documents to update:** `engineering/README.md`, `engineering/quality-checks.md`, `deployment/README.md`, `deployment/upgrades.md`, `implementation.md`, `docs/REPO_NAVIGATION_MAP.md`, `docs/adr/0912-*.md`.

### Ticket 12: rollout and two days of proof

- **Scope**, on the home server and in this order:
  1. Keep the env file, the Compose files and the images of the interim version as the way back.
  2. Write the new env file: every key of [Settings](#settings) gets its new value, also where an old value exists, and the hosted model keys stay. `DISCOVERY_OPEN_SOURCES` stays `mwmbl`. The interim Compose file is not used any more.
  3. Build and start the reviewed commit of the integration branch. Compare the rendered configuration and the digest of each running image with that commit.
  4. Run `scripts/endurance.py`, new, for 48 hours over the route of the agents. SearXNG stays at its version during that time.
  5. After it has passed, register the weekly job in the server's scheduler and remove the interim files, the test containers and their images.
- **When it does not pass:** below 107 of 112, the new version stays, step 5 waits, the ticket stays open and the cause is worked on. Below 80 of 100 at any point after the first 20 searches, the interim version returns at once.
- The operating notes are updated in the owner's private environment repository, not here.
- **Stories:** US-15, and US-03 and US-12 again on the final version.
- **Contract:** the US-15 row; an agent session on each of the owner's reachable machines completes one search.
- **Documents to update:** `docs/agents/verify.md` (the endurance check, as a human-gated sweep), `implementation.md`, `docs/REPO_NAVIGATION_MAP.md`.

## What the approval covers

Beyond the work in this repository, approving this specification allows:

1. verification stacks on the home server, one at a time, removed after each check;
2. replacing the interim version there with the delivered one, returning to it when the endurance check goes badly, and removing the test containers, images and folders of this effort;
3. a weekly job on the home server that runs the SearXNG update;
4. the 112 searches of the endurance check and up to twenty on the integration branch, which use the hosted model provider;
5. turning on the setting of this repository that lets its workflows open pull requests. The same setting would let a workflow approve one, which no workflow here does;
6. pushing the test branch `test/update-proposal`, and closing its pull request and deleting it after the check.

Merging into `dev` still needs the owner's instruction.
