# Decision records

One record per decision that explains today's behavior, grouped by capability. A record's title states the choice; one paragraph gives the context, the decision, the reason and the rejected alternative; a `Governs` line links what it governs. The rules are in [Documentation governance](../DOCUMENTATION_GOVERNANCE.md#principles).

Each capability has a block of one hundred numbers, which its heading names. A new record takes the number after the highest one its block has ever held. The numbers of deleted records, `0235`, `0302`, `0421` and `0714` among them, are not used again; `git log --diff-filter=D --name-only -- docs/adr` lists them.

## Search

Numbers `0100` to `0199`.

- [SearXNG runs unmodified behind an HTTP interface](0100-searxng-runs-unmodified.md)
- [SearXNG serves its results as JSON](0101-searxng-serves-json.md)
- [API-backed engines are the operator's choice](0103-api-backed-engines-are-the-operators-choice.md)
- [Engine failures are not an empty result](0105-engine-failures-are-not-an-empty-result.md)
- [SearXNG requests carry a loopback client address](0106-searxng-requests-carry-a-loopback-client-address.md)
- [The SearXNG limiter passes the container address range](0107-the-searxng-limiter-passes-the-container-range.md)
- [The URL count is capped before crawling](0110-the-url-count-is-capped-before-crawling.md)
- [A missing score becomes a rank score](0111-a-missing-score-becomes-a-rank-score.md)
- [The merge keeps the best upstream score](0112-the-merge-keeps-the-best-upstream-score.md)
- [URL ranking adds a quarter of the lexical score](0113-url-ranking-adds-a-quarter-of-the-lexical-score.md)
- [Selection favors different engines and domains](0114-selection-favors-different-engines-and-domains.md)
- [A search continues with the pages it can read](0115-a-search-continues-with-the-pages-it-can-read.md)
- [trafilatura cleans pages before chunking](0116-trafilatura-cleans-pages-before-chunking.md)
- [Only pages with equal full text are duplicates](0117-only-pages-with-equal-full-text-are-duplicates.md)
- [At most 50 chunks reach the reranker](0118-at-most-50-chunks-reach-the-reranker.md)
- [The pre-filter scores words and keeps every page](0119-the-pre-filter-scores-words-and-keeps-every-page.md)
- [Relevance is judged against the original query](0120-relevance-is-judged-against-the-original-query.md)
- [Chunks without a score get a floor score](0121-chunks-without-a-score-get-a-floor-score.md)
- [Discovery and chunking failures fail the call, reranking failures do not](0122-discovery-and-chunking-fail-the-call-reranking-does-not.md)
- [A page the chunker refuses is skipped](0123-a-page-the-chunker-refuses-is-skipped.md)
- [Search does not retry a failed stage](0124-search-does-not-retry-a-failed-stage.md)
- [The response is limited by tokens](0125-the-response-is-limited-by-tokens.md)
- [The relevance floor is strict and applies only to reranked scores](0126-the-relevance-floor-is-strict.md)
- [The evidence-quality gate is off by default](0127-the-evidence-quality-gate-is-off-by-default.md)
- [Evidence, diagnostics and raw Markdown have separate limits](0128-evidence-diagnostics-and-raw-markdown-have-separate-limits.md)
- [URL diagnostics keep selected URLs first](0129-url-diagnostics-keep-selected-urls-first.md)
- [Statistics belong to one request](0130-statistics-belong-to-one-request.md)
- [An empty search is a successful response with a reason](0131-an-empty-search-is-a-successful-response-with-a-reason.md)
- [Search keeps no index and stores no page](0132-search-keeps-no-index.md)
- [A search returns evidence, not prose](0133-a-search-returns-evidence-not-prose.md)
- [A document ID hashes the final URL and the full cleaned Markdown](0134-a-document-id-hashes-the-url-and-the-full-text.md)
- [Only a verified exact slice gets an evidence ID](0135-only-a-verified-exact-slice-gets-an-evidence-id.md)
- [Citation metadata keeps its source and its conflicts](0136-citation-metadata-keeps-its-source-and-conflicts.md)
- [Raw Markdown is matched to citations by source ID](0137-raw-markdown-is-matched-by-source-id.md)
- [The pipeline alone resolves request limits](0138-the-pipeline-alone-resolves-request-limits.md)
- [Three search profiles name preset limits](0139-three-search-profiles-name-preset-limits.md)
- [A search keeps the pages it split in time](0140-a-search-keeps-the-pages-it-split-in-time.md)
- [Search asks program interfaces and three engines without a key](0141-search-asks-program-interfaces-and-three-engines.md)
- [Requests to a source are spaced, and a refusal starts a growing rest](0142-requests-are-spaced-and-refusals-start-growing-rests.md)
- [Off-topic answers are dropped](0143-off-topic-answers-are-dropped.md)
- [Engines are reached through SearXNG, and one of them also through a browser](0144-engines-are-reached-through-searxng-and-one-also-through-a-browser.md)
- [The caller names the topic](0145-the-caller-names-the-topic.md)
- [A page is simplified before its text is extracted](0146-a-page-is-simplified-before-its-text-is-extracted.md)

## Page fetch

Numbers `0200` to `0299`.

- [Crawl4AI fetches every page](0200-crawl4ai-fetches-every-page.md)
- [A failed URL does not fail the batch](0201-a-failed-url-does-not-fail-the-batch.md)
- [An unsupported capability is an outcome](0205-an-unsupported-capability-is-an-outcome.md)
- [Challenges and empty shells are not content](0206-challenges-and-empty-shells-are-not-content.md)
- [Crawl4AI Markdown replaces empty cleaned text](0207-crawl4ai-markdown-replaces-empty-cleaned-text.md)
- [Only four response headers are kept](0209-only-four-response-headers-are-kept.md)
- [A page waits for its slots until the batch deadline](0236-a-page-waits-for-its-slots-until-the-batch-deadline.md)
- [The size limit counts what is returned](0237-the-size-limit-counts-what-is-returned.md)
- [A requested page and a site crawler have two identities](0238-a-requested-page-and-a-site-crawler-have-two-identities.md)
- [Some sites are read at their machine-readable address](0239-some-sites-are-read-at-their-machine-readable-address.md)
- [A browser session ends after 25 pages](0240-a-browser-session-ends-after-25-pages.md)
- [Pages are opened with the reduced browser](0241-pages-are-opened-with-the-reduced-browser.md)
- [The text of a page comes from its rendered HTML](0242-the-text-of-a-page-comes-from-its-rendered-html.md)
- [A short text file is content](0243-a-short-text-file-is-content.md)

## Site crawl

Numbers `0300` to `0399`.

- [Map and crawl share one admission policy](0312-map-and-crawl-share-one-admission-policy.md)
- [The default scope is the origin and directory of the seed's final URL](0313-default-scope-is-the-seed-directory.md)
- [Path filters are globs, not regular expressions](0314-path-filters-are-globs.md)
- [Discovery combines sitemaps and links, and search is optional](0315-discovery-combines-sitemaps-and-links.md)
- [Sitemap `lastmod` is modification data that is not trusted](0316-sitemap-lastmod-is-untrusted-modification-data.md)
- [The robots policy is first-party and refuses an unreachable origin](0317-first-party-robots-policy.md)
- [An unreachable robots snapshot lasts at most 60 seconds](0318-unreachable-robots-snapshots-last-sixty-seconds.md)
- [A block starts a cooldown, never an evasion](0319-blocks-start-a-cooldown.md)

## Chunking

Numbers `0400` to `0499`.

- [Chunk boundaries are optimized with dynamic programming](0400-optimize-chunk-boundaries-with-dynamic-programming.md)
- [Chunking runs as a separate service](0401-chunking-runs-as-a-separate-service.md)
- [The chunking service loads no embedding model](0402-chunking-service-loads-no-embedding-model.md)
- [A large text compares only neighboring segments](0403-large-texts-compare-only-neighboring-segments.md)
- [A large text breaks below the 25th percentile of similarity](0404-large-texts-break-below-the-25th-percentile.md)
- [An embedding failure returns chunks grouped by size](0405-embedding-failure-returns-chunks-grouped-by-size.md)
- [Every response names the path that made its chunks](0406-responses-name-the-path-that-made-the-chunks.md)
- [Limits without a solution group by size](0407-limits-without-a-solution-group-by-size.md)
- [A token is a whitespace-separated word](0408-a-token-is-a-whitespace-separated-word.md)
- [A strategy version pins chunk boundaries](0409-a-strategy-version-pins-chunk-boundaries.md)
- [A chunk holds at most 400 words](0410-a-chunk-holds-at-most-400-words.md)
- [The minimum chunk size and the segment size are 50 words](0411-minimum-and-segment-size-are-50-words.md)
- [The minimum chunk size is a soft limit](0412-the-minimum-chunk-size-is-a-soft-limit.md)
- [Contradictory sizes are rejected](0413-contradictory-sizes-are-rejected.md)
- [The text of a chunk request is limited to 200,000 characters](0414-chunk-text-is-limited-to-200000-characters.md)
- [The source type selects the text preparation](0415-the-source-type-selects-the-text-preparation.md)
- [Request metadata is copied without interpretation](0416-request-metadata-is-copied-without-interpretation.md)
- [The chunk handler is synchronous](0417-the-chunk-handler-is-synchronous.md)
- [The reward cache lives for one run](0418-the-reward-cache-lives-for-one-run.md)
- [Vectors and matrix are released before the chunks are built](0419-vectors-and-matrix-are-released-early.md)
- [The embedding endpoint is a full base URL](0420-the-embedding-endpoint-is-a-full-base-url.md)
- [The chunker is a first-party implementation of a published algorithm](0422-the-chunker-is-a-first-party-implementation.md)
- [Embedding batches run in parallel over one HTTP client](0423-embedding-batches-run-in-parallel-over-one-client.md)
- [A batch gets a second try after a momentary failure](0424-a-batch-gets-a-second-try-after-a-momentary-failure.md)

## URL safety

Numbers `0500` to `0599`.

- [Check target addresses in the orchestrator as well as in Crawl4AI](0500-check-addresses-in-the-orchestrator-and-in-crawl4ai.md)
- [Decide by resolved address and refuse a host when any address is blocked](0501-decide-by-resolved-address.md)
- [Read the blocked categories and addresses from the environment](0502-read-the-address-policy-from-the-environment.md)
- [Accept only `http` and `https` URLs](0503-accept-only-http-and-https-urls.md)
- [Resolve hosts in worker threads](0504-resolve-hosts-in-worker-threads.md)
- [Match a domain entry with the host and its subdomains](0505-match-domain-entries-with-subdomains.md)
- [Intersect the caller's domains with the operator's allowlist](0506-intersect-caller-domains-with-the-operator-allowlist.md)
- [Check the final URL after the fetch instead of probing redirects first](0507-check-the-final-url-after-the-fetch.md)
- [Keep the roles of a URL separate](0508-keep-the-roles-of-a-url-separate.md)
- [Remove only `utm_` parameters from the deduplication key](0509-remove-only-utm-parameters-from-the-deduplication-key.md)
- [Treat a declared canonical URL as information only](0510-treat-a-declared-canonical-url-as-information-only.md)
- [Encode hosts in the deduplication key with IDNA 2008](0511-encode-hosts-in-the-deduplication-key-with-idna-2008.md)
- [Let Crawl4AI's own proxy make the target connections](0512-let-crawl4ai-make-the-target-connections.md)
- [Give the crawler a control network and an egress network of its own](0513-give-the-crawler-two-networks-of-its-own.md)
- [Set the gateway priority on the crawler's egress network](0514-set-the-gateway-priority-on-the-crawler-egress-network.md)
- [Separate provider egress from crawler egress](0515-separate-provider-egress-from-crawler-egress.md)
- [Attach the orchestrator to the egress network](0516-attach-the-orchestrator-to-the-egress-network.md)
- [Keep the egress proxy in every stack](0517-keep-the-egress-proxy-in-every-stack.md)
- [Run Crawl4AI with the upstream hardening and probe its `/health`](0518-run-crawl4ai-with-the-upstream-hardening.md)

## Agent interface

Numbers `0600` to `0699`.

- [`/health` reports only its own process](0600-health-reports-only-its-own-process.md)
- [No built-in authentication, and loopback by default](0601-no-built-in-authentication-and-loopback-by-default.md)
- [`thorondor-mcp` is a REST proxy with shared contracts](0602-thorondor-mcp-is-a-rest-proxy-with-shared-contracts.md)
- [REST and MCP run the same operation](0603-rest-and-mcp-run-the-same-operation.md)
- [Contracts are versioned and reject unknown request fields](0604-contracts-are-versioned-and-change-only-by-addition.md)
- [Outcomes are closed codes](0605-outcomes-are-closed-codes.md)
- [Request bounds live on the shared models](0606-request-bounds-live-on-the-shared-models.md)
- [One resource policy limits every operation](0607-one-resource-policy-limits-every-operation.md)
- [Deadlines and disconnects cancel the work](0608-deadlines-and-disconnects-cancel-the-work.md)
- [MCP over HTTP is stateless at one path](0609-mcp-over-http-is-stateless-at-one-path.md)
- [A current MCP request without its version header is refused](0610-a-current-mcp-request-without-its-version-header-is-refused.md)
- [A failed tool call is a tool error with a flat body](0611-a-failed-tool-call-is-a-tool-error-with-a-flat-body.md)
- [An oversized response is refused, not cut](0612-an-oversized-response-is-refused-not-cut.md)
- [`/mcp` accepts only allowed Host and Origin values](0613-mcp-accepts-only-allowed-host-and-origin-values.md)
- [The legacy MCP handshake is served](0614-the-legacy-mcp-handshake-is-served.md)
- [Whitespace around MCP headers is ignored](0615-whitespace-around-mcp-headers-is-ignored.md)
- [MCP cache hints are private with no lifetime](0616-mcp-cache-hints-are-private-with-no-lifetime.md)
- [Prompts and resources stay empty and lists send no notification](0618-prompts-and-resources-stay-empty-and-lists-send-no-notification.md)
- [One request ID follows a request through every service](0620-one-request-id-follows-a-request-through-every-service.md)
- [Logs are JSON with listed fields and a hashed query](0621-logs-are-json-with-listed-fields-and-a-hashed-query.md)
- [Web content is labeled as untrusted](0622-web-content-is-labeled-as-untrusted.md)
- [No schedules, notifications, webhooks or browser actions](0623-no-schedules-notifications-webhooks-or-browser-actions.md)
- [The MCP Python SDK 2 serves the protocol](0624-the-mcp-python-sdk-2-serves-the-protocol.md)
- [The conformance claim covers only the tool server](0625-the-conformance-claim-covers-only-the-tool-server.md)
- [A conformance run is judged from its own manifest](0626-a-conformance-run-is-judged-from-its-own-manifest.md)
- [An unknown conformance check fails the run](0627-an-unknown-conformance-check-fails-the-run.md)
- [The conformance tools are pinned exactly and twice](0628-the-conformance-tools-are-pinned-exactly-and-twice.md)
- [A fetch takes at most four URLs](0629-a-fetch-takes-at-most-four-urls.md)
- [One process serves every agent](0630-one-process-serves-every-agent.md)
- [`web_fetch` is annotated as read-only](0631-web-fetch-is-annotated-as-read-only.md)

## Configurator

Numbers `0700` to `0799`.

- [A managed project runs published images](0700-managed-project-runs-published-images.md)
- [The command writes only the files a managed project lacks](0701-write-only-absent-project-files.md)
- [A generated overlay gives the chunker egress only for an external embedding server](0702-generated-overlay-for-external-embedding-servers.md)
- [The mode is read from the endpoints](0703-read-the-mode-from-the-endpoints.md)
- [A save merges, completes and restricts the environment files](0704-merge-complete-and-restrict-environment-files.md)
- [The dashboard keeps no unsaved state](0705-dashboard-keeps-no-unsaved-state.md)
- [A save generates a service secret only when it is blank](0706-generate-a-service-secret-only-when-blank.md)
- [The connection test sends real model requests](0707-connection-test-sends-real-model-requests.md)
- [Model files are pinned by revision and checksum and never overwritten](0708-pin-model-files-and-never-overwrite-them.md)
- [Choosing llama.cpp downloads the missing models](0709-choosing-llamacpp-downloads-the-missing-models.md)
- [The dashboard uses a menu and arrow keys, without letter shortcuts](0710-menu-and-arrow-keys-without-letter-shortcuts.md)
- [Uninstall deletes the Compose volumes](0711-uninstall-deletes-the-compose-volumes.md)
- [The install scripts install the command with uv from the Git repository](0712-install-with-uv-from-the-git-repository.md)
- [Wire MCP preselects the stdio command](0713-wire-mcp-preselects-the-stdio-command.md)
- [A deployment waits for the process and then runs one live search](0715-wait-for-the-process-then-run-one-live-search.md)

## Deployment

Numbers `0800` to `0899`.

- [Third-party images and models are pinned](0800-pinned-images-and-models.md)
- [Production runs first-party images published by one workflow](0801-published-first-party-images.md)
- [Every environment key is explicit](0802-explicit-environment-keys.md)
- [Model servers are operator endpoints with optional profiles](0803-operator-model-endpoints.md)
- [llama.cpp servers are an alternative to the bundled servers](0804-llamacpp-profile.md)
- [The deploy and smoke scripts stay beside the dashboard](0805-scripts-beside-the-dashboard.md)
- [Crawl4AI is an upstream image called over HTTP](0806-crawl4ai-upstream-image.md)
- [The chunking service has a memory limit](0807-chunker-memory-limit.md)
- [The orchestrator and the chunking service run under an init process](0808-init-process.md)
- [First-party images run as a non-root user](0809-non-root-images.md)
- [llama.cpp servers use a context of 8192 and CLS pooling](0810-llamacpp-server-values.md)
- [SearXNG reads its configuration from a mounted folder](0811-searxng-configuration-mount.md)
- [Embedding requests use batches of 64 texts, and a text has 30 seconds](0812-embedding-batch-and-timeout.md)
- [Security fixes ship only in the next release](0813-security-fixes-ship-in-the-next-release.md)
- [The README starts the llama.cpp stack built from source](0814-readme-starts-the-llamacpp-stack-from-source.md)
- [A deployment updates SearXNG itself](0815-a-deployment-updates-searxng-itself.md)
- [The stack uses the name servers of its host](0816-the-stack-uses-the-name-servers-of-its-host.md)

## Engineering

Numbers `0900` to `0999`.

- [Pipeline stages sit behind Protocol interfaces](0900-pipeline-stages-behind-protocols.md)
- [No source comes from Wigolo, Firecrawl, SearXNG or Crawl4AI](0901-no-source-from-reference-projects.md)
- [Services install complete dependency locks](0902-complete-dependency-locks.md)
- [SonarQube analyzes pushes to `dev` on the organization's own runner](0903-sonarqube-on-dev.md)
- [Code carries no explanatory comments](0904-no-explanatory-comments.md)
- [The release guard runs the documentation checker](0905-release-guard-checks-documentation.md)
- [The specification has one folder per area of behavior](0906-capabilities-follow-behavior.md)
- [Only the configurator has product contracts](0907-contracts-only-for-the-configurator.md)
- [Facts that the repository cannot check are on one dated page](0908-uncheckable-facts-are-on-one-dated-page.md)
- [Environment variables are described on one page](0909-environment-variables-are-described-on-one-page.md)
- [Shared private standards are linked only from the agent and engineering pages](0910-private-standards-are-linked-from-two-places.md)
- [Pages describe what the code does, and weaknesses are reported privately](0911-pages-describe-what-the-code-does.md)
- [Updates arrive as one weekly proposal](0912-updates-arrive-as-one-weekly-proposal.md)
- [A deployment proves itself over two days](0913-a-deployment-proves-itself-over-two-days.md)
