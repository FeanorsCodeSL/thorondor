# Glossary

The language of Thorondor: the words its users, its documentation and its code share, grouped by the area that uses them. A term another repository owns is linked to that repository's glossary, not defined here. Type names are not terms; the [system specification](docs/specification/README.md) names them.

## Language

### Search

**Sub-query**:
One query that the planner forms from the caller's query and that discovery sends to the sources that are free for it.
_Avoid_: search term (a word of the query), expanded query

**Discovery**:
Turning sub-queries into candidate URLs by asking sources, before any page is read.
_Avoid_: search (the whole path from a query to passages), crawl (reading the pages of one site)

**Source**:
One place that discovery asks for results, with a pause, a rest and sometimes an allowance of its own. A source is the browser backup, or has a name in SearXNG and is a program interface, an engine, or belongs to a topic.
_Avoid_: provider (the service behind one or more sources), backend (SearXNG itself)

**Rest**:
The time in which a source is not asked because it refused. It grows with each refusal in a row and outlasts a restart.
_Avoid_: pause (the short gap after every request), suspension (the rest that SearXNG itself would start), cooldown (the wait of a site crawl after a block)

**Browser backup**:
The source that opens the result page of DuckDuckGo in a real browser when the other sources bring too few URLs.
_Avoid_: fallback (what replaces a failed planner, chunker or reranker), browser search

**Engine**:
One public search provider that SearXNG queries.
_Avoid_: backend (SearXNG itself), provider (a server that runs a model)

**Unresponsive engine**:
An engine that was asked and brought nothing usable inside an answer that otherwise succeeds: it was reported as failed, or its answer was off topic.
_Avoid_: dead engine, missing engine, resting engine (it is not asked)

**Contribution**:
One engine's report of one URL for one sub-query.
_Avoid_: hit, vote (contributions do not change the ranking)

**Discovery status**:
Whether discovery worked: `ok`, `degraded` when an engine or a sub-query failed and results remain, or `unavailable` when none remain or no source could be asked.
_Avoid_: health (the state of the process, independent of a search)

**Search profile**:
A named set of limits for a search: `quick`, `research` or `deep`.
_Avoid_: profile alone (a Compose file and the conformance run have profiles too)

**Token budget**:
The most tokens the passages of one response may hold.
_Avoid_: context window (the limit of a language model), max tokens

**URL diagnostic**:
The record of why a search selected or left out one discovered URL.
_Avoid_: fetch outcome (what happened when the page was read)

**Pre-filter**:
The step that limits the chunks sent to the reranker by comparing words.
_Avoid_: selection (it chooses URLs), relevance floor (it uses the reranker's scores)

**Relevance floor**:
The score a reranked chunk must exceed to stay in the answer.
_Avoid_: threshold, floor score (a score given to a chunk that has none)

**Floor score**:
The score below every received one that a chunk gets when the reranker did not score it.
_Avoid_: relevance floor (the limit that drops chunks), zero score

**Position fallback**:
The order of the chunks before reranking, used as the ranking when the reranker is down.
_Avoid_: default ranking

**Evidence-quality gate**:
The optional step that drops chunks made of menus, footers or generic links.
_Avoid_: quality score (the gate gives none), cleaning (it works on the whole page)

### Evidence

**Passage**:
A piece of page text that a search returns, with its score and its citation.
_Avoid_: snippet (the short text a search engine shows), chunk (a piece of text before it is chosen), answer

**Citation**:
The source of one or more passages: the page's URL, title, metadata and document ID.
_Avoid_: reference, link

**Cleaned Markdown**:
The text of a page after menus and other repeated parts are removed; passages quote it.
_Avoid_: raw Markdown (the text before cleaning), page content

**Verbatim**:
Said of a passage that equals, character by character, the slice of cleaned Markdown its offsets name, and of a chunk that equals the same kind of slice of the text sent to the chunking service.
_Avoid_: exact match (a search method), quoted, approximate (offsets that only point near the text)

**Evidence span**:
The start and end of a passage in the cleaned Markdown, counted in Unicode code points, with the end excluded.
_Avoid_: range, byte offsets

**Document ID**:
The identifier of one text at one final URL; it changes when either changes.
_Avoid_: page ID, `source_id` (a number inside one search)

**Evidence ID**:
The identifier of one exact slice of one document.
_Avoid_: citation ID (a number inside one response)

### Page fetch

**Requested page**:
A page that a caller asks for by its URL or that a search found. Thorondor opens it as a normal browser would and without the robots rules of the site.
_Avoid_: known URL (only the URL a caller gives), user-triggered fetch

**Machine-readable address**:
The address at which a site gives programs the text of one of its pages, and which Thorondor reads instead of that page.
_Avoid_: API endpoint (a route of Thorondor), mirror

**Fetch outcome**:
The one word that says how the fetch of a URL ended, such as `content`, `challenge` or `upstream_timeout`. Each URL of a request has its own.
_Avoid_: terminal outcome, error, status (the HTTP status code of the page)

**Fetch capability**:
Something a request asks of a fetch: Markdown, links, metadata, raw HTML, or permission to read a PDF or a document.
_Avoid_: capability alone (an area of the system specification), feature

**Challenge**:
A page that a site shows instead of its content to check that the reader is a person.
_Avoid_: captcha (one kind of challenge), block

**Empty shell**:
A page that holds scripts and almost no text, because the content appears only when the scripts run.
_Avoid_: blank page, SPA

**Structured format**:
A kind of structured output that a request names: `links`, `tables`, `json_ld` or `json_schema`.
_Avoid_: structured profile, profile (a set of search limits)

**Schema extraction**:
Filling a caller's schema with values from a page, proposed by a language model and accepted only with exact evidence.
_Avoid_: model extraction, JSON mode

**Page cache**:
The optional store of fetched pages that only known-URL fetches use.
_Avoid_: corpus, index, crawl cache

**Stale window**:
The time after a stored page stops being fresh in which a request may still ask to get it while it is refreshed.
_Avoid_: grace period, retention (the time until the stored page is deleted)

**Removal record**:
A stored `404` or `410` answer that shows that a page is gone.
_Avoid_: tombstone (the code also uses it for an expired crawl job)

**Page change**:
The result of comparing a fetched page with its stored version: new, same, changed or removed.
_Avoid_: diff (the list of lines that differ), update

**Target watch**:
A check of one element of a page for a move from one declared state to another. It runs only when a caller asks.
_Avoid_: monitor, alert, subscription

**Baseline**:
The last state in which the target of a watch was found, and with which the next check compares.
_Avoid_: snapshot (the robots rules kept for a site), history

### Site map and crawl

**Site crawler**:
Thorondor while it maps or crawls a site, crawl jobs included. It says who it is and obeys the robots rules of the site.
_Avoid_: bot, crawler alone (Crawl4AI, the service that opens every page)

**Site map**:
The list of URLs that Thorondor finds on one site, each with its sources, its states and the reason when it was left out.
_Avoid_: sitemap (the XML file a site publishes), site index

**Sitemap**:
The XML file in which a site lists its own URLs or its other sitemaps.
_Avoid_: site map (the list Thorondor returns)

**Crawl**:
A site map that also returns the content of the pages it fetched, within limits on pages, depth and URLs.
_Avoid_: scrape, spider; crawl for the reading of a known URL (that is a fetch)

**Seed**:
The URL at which a site map or crawl starts.
_Avoid_: root, start page

**Effective URL**:
The final URL of the seed after its redirects. Its origin and directory set the crawl scope.
_Avoid_: canonical URL (a claim that a page makes about itself)

**Crawl scope**:
The set of URLs that a site map or crawl may fetch: by default those in the origin and directory of the effective URL.
_Avoid_: job scope (the label that separates the jobs of callers), domain filter

**Admitted**:
Accepted for fetching after the scope, address and robots checks. A URL that is not admitted is filtered.
_Avoid_: allowed (what one robots rule says), selected (what search does with its candidates)

**Robots snapshot**:
The robots rules of one origin as read at one moment, with the state available, unavailable or unreachable.
_Avoid_: robots cache entry

**Politeness**:
The spacing between requests to one host.
_Avoid_: rate limit (the refusal of callers when all slots are in use), throttling

**Cooldown**:
The longer pause of one host after it answered 403 or 429.
_Avoid_: backoff (the wait before a crawl job repeats an attempt), ban

### Crawl jobs

**Crawl job**:
A crawl that is stored and runs in the background, so that a caller can poll it, read partial results, cancel it and find it again after a restart.
_Avoid_: task, asynchronous crawl

**Job scope**:
The label that separates the crawl jobs of different callers. It does not authenticate a caller.
_Avoid_: tenant, user, crawl scope (the URLs a crawl may fetch)

**Idempotency claim**:
The hold that a create request takes on its idempotency key inside a job scope. It lasts until the job expires.
_Avoid_: lock, deduplication (two URLs or documents that are the same)

**Attempt**:
One run of a crawl job from its seed. A retry and a restart each start a new attempt.
_Avoid_: retry (only the attempts after the first)

**Expired job**:
A finished job whose results are deleted and whose record remains for a short time to say so.
_Avoid_: tombstone (the code also uses it for a removal record)

### Chunking

**Segment**:
A small piece of a text, at most 50 tokens by default, that the chunker cuts first and never splits again. Chunks are made of adjacent segments.
_Avoid_: chunk (the finished passage), sentence (a segment can hold several or a part of one)

**Chunk**:
A run of adjacent segments of one text that the chunking service returns as one passage, with its size and its offsets.
_Avoid_: segment (the smaller piece a chunk is made of), block

**Token**:
In every chunk size, count and token budget, one word between whitespace. It is not a token of a model.
_Avoid_: model token (the unit of a model's tokenizer), character

**Semantic reward**:
The sum of the similarities of every pair of segments inside a chunk. The chunker chooses the boundaries that make the total reward highest.
_Avoid_: score (the relevance that the reranker gives to a passage)

**Strategy version**:
A named, fixed set of chunk sizes, such as `cluster-semantic@1`, that a caller can store to tell whether two chunkings are comparable.
_Avoid_: chunk strategy (the path that made a chunk), model version

**Chunk strategy**:
The path that made a chunk: one segment, the optimizer, the neighbor comparison or grouping by size.
_Avoid_: strategy version (the set of sizes)

**Embedding degraded**:
The state of chunks that were grouped by size alone because the embedding request failed.
_Avoid_: chunker unavailable (no chunks at all), reranker degraded

**Exact mode**:
The way of chunking in which every chunk is an unchanged slice of the text that was sent.
_Avoid_: raw mode

**Golden file**:
A reviewed file of expected chunks that a test compares with the current output, so that a moved boundary fails the test.
_Avoid_: snapshot, fixture (input of a test)

### URL safety and networks

**Address policy**:
The configured rule that decides from the IP addresses of a host whether the orchestrator sends a URL to the crawler.
_Avoid_: SSRF filter, firewall (a network device), blocklist (the operator's list of hosts)

**Blocked category**:
A class of IP addresses, such as loopback or private, that the address policy refuses.
_Avoid_: blocked range (a list of networks)

**Special address**:
A single IP address, such as the one of a cloud metadata service, that the address policy refuses whatever its category.
_Avoid_: special IP

**Domain list**:
A list of hosts, set by the operator or by a search request, that permits or blocks each host and its subdomains.
_Avoid_: domain policy, address policy (the rule about IP addresses)

**Final URL**:
The URL that the crawler reports for a page after redirects.
_Avoid_: canonical URL (what a page declares about itself), effective URL (the final URL of the seed of a site crawl)

**Deduplication key**:
The normalized form of a URL that decides whether two URLs are the same page of a site crawl.
_Avoid_: cache key (the key of a stored page), normalized URL (the form that search merges by)

**Declared canonical URL**:
The address that a page names as its canonical one. It is information about the page and is never followed.
_Avoid_: canonical URL, final URL (where the fetch ended)

**Control network**:
The internal network over which only the orchestrator reaches the crawler's API.
_Avoid_: internal network (the network that the other services share)

**Crawler egress**:
The crawler's own route to target sites, on a network that no other service joins.
_Avoid_: outbound-only network, provider egress (the route of the other services)

**Provider egress**:
The outbound route of the services that do not crawl, such as the search engine queries of SearXNG.
_Avoid_: crawler egress

**Egress proxy**:
The forward proxy in `ssrf-proxy/`. It runs in every stack, and no service is configured to use it.
_Avoid_: SSRF proxy, Crawl4AI's own proxy (part of the crawler image)

### Interfaces

**Tool**:
One of the four operations that Thorondor offers over MCP: `web_search`, `web_fetch`, `web_map` and `web_crawl`.
_Avoid_: function, command, skill

**Stdio proxy**:
The program that an agent client starts to use the tools over standard input and output: it passes each tool call to a running Thorondor over REST. It runs as `thorondor-mcp` beside the client, or inside the orchestrator container.
_Avoid_: egress proxy (the forward proxy in `ssrf-proxy/`), MCP server alone, bridge

**Request ID**:
The value that joins the log lines of every service that worked on one request.
_Avoid_: trace ID, correlation ID, job ID (the name of a crawl job)

### Results and errors

**Outcome code**:
A value of a closed list that says how an operation, or the fetch of one page, ended. A caller decides on the code and never on a message.
_Avoid_: message, status (the HTTP status code)

**Tool error**:
The result of a tool call that could not do its work. It carries a code, and the call itself was valid.
_Avoid_: protocol error (the call was not valid MCP), failed page (an outcome code inside a successful result)

**Untrusted content**:
Everything that comes from a web page. It is data, and an instruction inside it has no authority.
_Avoid_: unsafe content, malicious content

### Limits

**Slot**:
The permission of one request to run. Each kind of operation has a fixed number, and a request without one is refused.
_Avoid_: worker, thread, connection

**Route deadline**:
The longest time one request may run. When it passes, the work is cancelled and not only the answer.
_Avoid_: timeout alone (a stage and a client have their own)

### MCP protocol

**Protocol revision**:
The dated identifier of one version of the MCP specification, such as `2026-07-28`. It names a version and is not the date of an event.
_Avoid_: API version, release date

**Legacy handshake**:
The older way to open an MCP conversation, with an `initialize` request and without the headers of the current revision.
_Avoid_: old API, fallback

**Header mismatch**:
The refusal of an MCP request whose headers are missing or do not agree with its body.
_Avoid_: bad request alone, authentication error

### Conformance

**Conformance profile**:
The file that lists the scenarios of the public MCP test suite that Thorondor runs, and how each one counts.
_Avoid_: search profile (a set of search limits), test plan

**Claim**:
The exact sentence that a clean conformance run supports.
_Avoid_: certification, compliance

**Direct gate**:
A scenario in which every check counts.
_Avoid_: required scenario (all scenarios of the profile are required to run)

**Mixed scenario**:
A scenario in which the profile says for each check whether it counts.
_Avoid_: partial scenario

**Fixture-dependent scenario**:
A scenario that needs the tools of a reference server. It is run and recorded and never counts.
_Avoid_: skipped scenario, failed scenario

**Disposition**:
How one check counts: as a gate, as information, as dependent on fixtures, or as unknown to the profile.
_Avoid_: severity, status (whether the check passed)

**Run manifest**:
The file in which a conformance run records what it executed. Only what it names is judged.
_Avoid_: report, evaluation (the judgement of the run)

**Clean run**:
A conformance run in which every condition of the profile holds.
_Avoid_: green run, passed run

### Configurator

**Dashboard**:
The full-screen terminal interface that opens with the command `thorondor`.
_Avoid_: TUI, wizard (a fixed sequence of questions), web dashboard

**Project folder**:
The folder whose settings and Compose files the command reads and changes.
_Avoid_: working directory (the folder a shell is in), installation

**Managed project**:
A project folder that the command created, marked as its own and filled with the packaged files.
_Avoid_: managed installation, checkout (a copy of the repository)

**Model mode**:
Where the embedding model and the reranker run: in containers of the stack with Text Embeddings Inference, in containers of the stack with llama.cpp, or on servers a person already runs.
_Avoid_: profile (the Compose profile a mode activates), backend

**Own endpoint**:
The address of a model server that a person runs outside the stack. The dashboard calls the mode for it "BYO", bring your own.
_Avoid_: custom endpoint, external provider (a hosted service)

**Host overlay**:
The generated Compose file that lets the chunker reach an embedding server outside the stack.
_Avoid_: override file, production slice (the image-only Compose file)

**Host rewrite**:
The replacement of `localhost` in an own endpoint with the name by which a container reaches the computer it runs on.
_Avoid_: redirect, proxy

**Issue**:
A problem in the settings of a project, with a severity and the dashboard action that solves it.
_Avoid_: error (one of the severities), ticket (a tracked piece of work)

**Connection test**:
A minimal real request to a model server that a person starts from the dashboard.
_Avoid_: health check (reports only that a process runs), probe

**Model file**:
A file with the weights of one model, in the GGUF format that llama.cpp loads.
_Avoid_: GGUF, model (the model itself, whatever its file)

**Agent client**:
A program on a person's computer that runs an agent and can call MCP tools, such as Claude Code, Codex or OpenCode.
_Avoid_: harness, agent (what the client runs), caller (anything that sends a request)

**Wire**:
To write the MCP entry of Thorondor into the configuration of an agent client.
_Avoid_: install, register

**Delivery**:
How a wired agent client reaches the tools: by starting the command `thorondor-mcp` or by calling the HTTP address of the stack.
_Avoid_: transport (the protocol term), mode

### Deployment

**Base stack**:
The Compose services that `docker-compose.yml` starts without a profile: the orchestrator, the chunking service, the egress proxy, SearXNG and Crawl4AI.
_Avoid_: core stack, default stack (for the services without model servers)

**Model server**:
The program that answers embedding, rerank or chat requests over HTTP. Thorondor calls it and never contains its model.
_Avoid_: provider, inference container (for a server of any origin)

**Bundled model servers**:
The embedding server and the reranker that a Compose profile starts beside the base stack.
_Avoid_: bundled models (for the servers), default models

**llama.cpp overlay**:
The Compose file that replaces both bundled model servers with llama.cpp servers that read local GGUF files.
_Avoid_: llama.cpp stack, local mode (for the Compose file)

**Production slice**:
The Compose file that runs published images only and joins a Docker network of another stack, which holds the model servers and the callers.
_Avoid_: production overlay, production stack (it is complete without a second Compose file and starts no model server)

**Shared network**:
The existing Docker network that the production slice joins and that `THORONDOR_APP_NETWORK` names.
_Avoid_: app network (outside the Compose file), internal network (for a network that Compose creates)

**First-party image**:
The image of the orchestrator, the chunking service or the egress proxy, built from this repository.
_Avoid_: Thorondor image (without saying which of the three)

**Digest reference**:
An image name followed by `@sha256:` and a hash. It names one build for good, while a tag can move to another build.
_Avoid_: pinned tag, version (for a digest)

**Environment template**:
A tracked `.env*.example` file that holds every key with its default. An operator copies it and edits the copy.
_Avoid_: example env, sample configuration

**Smoke check**:
A live search that a script sends to a running stack, with conditions on the answer.
_Avoid_: smoke test (for a pytest test), health check (for a request to `/health`)

**Investigation mode**:
The variant of the smoke check that sends two broader searches and requires URL diagnostics.
_Avoid_: research mode, `research` (for the search profile)

### Development and checks

**Release guard**:
The check that proves, without starting a container, that the Compose files, image references, dependency locks, copied files, install scripts and documentation of the repository are consistent. It has a Bash and a PowerShell version and runs on every push and pull request.
_Avoid_: CI (the workflows, which run other checks too), smoke check (a live search against a running stack)

**Pipeline seam**:
A place in the search and fetch pipeline where one part can be replaced by another with the same interface.
_Avoid_: plugin (code that a person installs), hook (a callback)

**Fake**:
A deterministic stand-in for a pipeline part that a test uses instead of the real service.
_Avoid_: mock (a recorder of calls)

**Dependency lock**:
The file that lists every direct and indirect package of a service at one exact version.
_Avoid_: requirements (the direct packages only)
