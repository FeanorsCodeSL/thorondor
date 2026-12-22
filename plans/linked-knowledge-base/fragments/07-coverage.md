# Coverage of agent-interface

Line numbers are those of `c831736`. Page names are under `docs/specification/agent-interface/`. A row covers the part of its lines that is about this capability; the ticket named in the reason covers the rest.

## Legacy passages

| Legacy lines | Result | Target or reason |
|---|---|---|
| `README.md:14-16` | moved | Record `0623`; the name of the other product is dropped |
| `README.md:42` | moved | `README.md`, `Surface` |
| `README.md:48` | moved | `README.md`, `Where to change it`, for the conformance scripts; the rest is `engineering` (10) |
| `README.md:113-116` | moved | `stdio-routes.md`; `thorondor doctor` is `configurator` (08) |
| `README.md:236` | moved | `health.md` |
| `README.md:236-240` | dropped | The registry of another product |
| `README.md:242-262` | moved | `rest-routes.md`, `request-fields.md` |
| `README.md:264-286` | linked | The root `README.md` has a request to try; the examples per shell are dropped |
| `README.md:288-301` | moved | `request-fields.md`; what a field changes in the search is `search` (02) |
| `README.md:303-389` | moved | `search-response.md`; the example object is dropped, because the tables hold every field |
| `README.md:391-406` | moved | `search-response.md`, with all fields of `stats`; how each is computed is `search` (02) |
| `README.md:408` | moved | `search-response.md`, `outcome-codes.md`; when each reason arises is `search` (02) |
| `README.md:410` | linked | `search-response.md` for the fields; the evidence rules are `search` (02) |
| `README.md:412` | moved | `rest-routes.md`, record `0604` |
| `README.md:414-426` | moved | `request-fields.md`, `fetch-response.md`, `structured-results.md`; the behavior is `page-fetch` (03) |
| `README.md:428-432` | moved | `request-fields.md`, `site-responses.md`; the behavior is `site-crawl` (04) |
| `README.md:434-448` | moved | `request-fields.md`, `crawl-job-responses.md`, `errors-and-status-codes.md`; the behavior is `site-crawl` (04) |
| `README.md:450-460` | moved | `mcp-tools.md`, `mcp-protocol.md` |
| `README.md:462-474` | dropped | The capability map belongs to the MCP SDK, and no test of this repository shows it; the claim is in `mcp-conformance.md` |
| `README.md:476-479` | moved | `mcp-protocol.md`, `mcp-tools.md`, record `0618` |
| `README.md:481-486` | moved | `mcp-tools.md` |
| `README.md:488-496` | moved | `mcp-tools.md`, `mcp-protocol.md`; corrected: an MCP error is flat and is not the REST body |
| `README.md:498-513` | moved | `errors-and-status-codes.md`, `mcp-tools.md`, `mcp-protocol.md`, records `0611`, `0612`; corrected: an oversized body on `/mcp` is `413` with the REST shape |
| `README.md:515-528` | moved | `mcp-protocol.md`, `stdio-routes.md`, records `0610`, `0614`, `0615`; the `406` for `Accept`, `*/*` and the tool-name mismatch are dropped, because no test of this repository shows them |
| `README.md:530-564` | moved | `mcp-conformance.md`, records `0618`, `0625`, `0626`; corrected: the 37 scenarios are 3, 2 and 32, and the 13 others are never run |
| `README.md:566-577` | moved | `mcp-tools.md`; corrected: the wire form is `params.arguments`, not `input` |
| `README.md:579-584` | moved | `stdio-routes.md` |
| `README.md:586-602` | moved | `health.md`, record `0600` |
| `README.md:604-606` | moved | `logging-and-request-ids.md`, record `0620` |
| `README.md:608-629` | moved | `logging-and-request-ids.md`; corrected: the hash has 16 characters, and all fields are listed |
| `README.md:631` | moved | `logging-and-request-ids.md`; corrected: the `httpx` logger writes the query at `INFO` |
| `AGENTS.md:17` | linked | `README.md`, `Where to change it`, for the conformance scripts; the rest is `engineering` (10) |
| `AGENTS.md:25-35` | moved | `README.md`, `Surface`; the behavior is in the capability of each operation |
| `AGENTS.md:36-37` | moved | `stdio-routes.md`, record `0602`: the stdio proxy forwards the four tools |
| `AGENTS.md:55-56` | linked | `rest-routes.md` states that jobs have no MCP tool; the decision is `site-crawl` (04), record `0301` |
| `AGENTS.md:56-58` | moved | `rest-routes.md`, record `0623`: no schedules, notifications, webhooks or browser actions; the name of the other product is dropped |
| `AGENTS.md:102` | moved | `outcome-codes.md`, record `0605`, for typed outcomes; "not generated prose" is `search` (02) |
| `AGENTS.md:103` | moved | `untrusted-content.md`, record `0622`: page text and structured values are untrusted |
| `AGENTS.md:116-117` | dropped | The list of documents is replaced by the maps |
| `AGENTS.md:135-137` | moved | `README.md`, `How it behaves` and `Outcomes to preserve`: REST and MCP parity (`0603`), closed outcome codes (`0605`), bounded work (`0607`), cancellation (`0608`), untrusted labels (`0622`). Address and robots rules are `url-safety` (06) and `site-crawl` (04) |
| `AGENTS.md:140-146` | linked | `mcp-conformance.md` for the conformance run; the other commands are `engineering` (10) |
| `docs/architecture/overview.md:17` | moved | `README.md`, `Surface`; `request-limits.md` for the shared limits |
| `docs/architecture/overview.md:19` | linked | The shared clients and settings are `deployment` (09) and `site-crawl` (04) |
| `docs/architecture/overview.md:21-34` | moved | `mcp-protocol.md`, `mcp-conformance.md` |
| `docs/architecture/overview.md:36-45` | moved | `mcp-protocol.md`, `mcp-tools.md`, `access.md`; corrected: the shape of a tool error |
| `docs/architecture/overview.md:108` | moved | `logging-and-request-ids.md` |
| `docs/architecture/overview.md:176` | moved | Record `0623`; the name of the other product is dropped |
| `docs/architecture/overview.md:177-178` | moved | `access.md`, record `0601` |
| `docs/architecture/pipeline-workflow.md:70` | linked | `request-limits.md` for the shared limits; watches are `page-fetch` (03) |
| `docs/architecture/pipeline-workflow.md:188-212` | moved | `health.md`; the health checks of SearXNG and Crawl4AI are `deployment` (09) |
| `docs/architecture/pipeline-workflow.md:214-234` | moved | `mcp-tools.md`, `mcp-protocol.md`, record `0603`; the diagram is dropped, because the numbered steps say the same |
| `docs/architecture/pipeline-workflow.md:236` | moved | `logging-and-request-ids.md` |
| `docs/architecture/pipeline-workflow.md:238-251` | moved | `mcp-protocol.md`; corrected: only the missing version header is refused by this repository's code, whatever the method |
| `docs/architecture/pipeline-workflow.md:253-270` | moved | `mcp-tools.md`, `errors-and-status-codes.md`, `stdio-routes.md` |
| `docs/architecture/pipeline-workflow.md:272-281` | moved | `mcp-conformance.md` |
| `docs/architecture/security.md:10` | moved | `logging-and-request-ids.md`, corrected as for `README.md:631` |
| `docs/architecture/security.md:11` | moved | `untrusted-content.md` |
| `docs/architecture/security.md:13` | moved | `request-limits.md`, `request-fields.md` |
| `docs/architecture/security.md:76-89` | moved | `logging-and-request-ids.md`; corrected: "never logged" is true for the orchestrator's own events and not for `httpx` |
| `docs/architecture/security.md:113-120` | moved | `access.md`; firewall and binding values are `deployment` (09) |
| `docs/architecture/security.md:129-131` | moved | `access.md`, `request-limits.md`, record `0601`; one replica and REST-only jobs are `site-crawl` (04) |
| `docs/architecture/security.md:132` | moved | `untrusted-content.md` |
| `docs/architecture/deployment.md:219-225` | moved | `stdio-routes.md`; `thorondor doctor` and `uninstall` are `configurator` (08) |
| `docs/architecture/deployment.md:227-237` | moved | `access.md` |
| `docs/architecture/deployment.md:239-250` | moved | `mcp-conformance.md` |
| `docs/architecture/deployment.md:451-453` | linked | `access.md` for the rule; the checklist is `deployment` (09) |
| `docs/architecture/deployment.md:458` | moved | `logging-and-request-ids.md`; corrected: the lines go to standard error |
| `docs/architecture/deployment.md:460` | moved | `health.md` |
| `docs/architecture/configuration-reference.md:26-46` | linked | `request-limits.md` for the effect and the statuses; defaults are `deployment` (09) |
| `docs/architecture/configuration-reference.md:188-193` | moved | `access.md`; corrected: both variables are optional. Defaults are `deployment` (09) |
| `docs/architecture/url-identity-and-outcomes.md:63-75` | moved | `outcome-codes.md`; the cache states are `fetch-response.md`; the meaning of each code is in the capability of its operation |
| `docs/architecture/url-identity-and-outcomes.md:77-79` | moved | `access.md`, record `0601`; the sentence about the crawler's networks is `url-safety` (06) |
| `docs/architecture/dependencies.md:57` | linked | `mcp-protocol.md` for the pinned SDK; licenses are `engineering` (10) |
| `docs/architecture/dependencies.md:120-121` | moved | `mcp-conformance.md`; the other jobs of the workflow are `engineering` (10) |

## Decision candidates

From `research/mcp-conformance.md`:

| Candidate | Record, or the reason for none |
|---|---|
| List-change notifications are not sent and do not gate | `0618` |
| Fixture-dependent scenarios never establish a pass | `0625` |
| The claim is limited to a selected tool-server profile | `0625` |
| A run needs a fresh output directory and is evaluated from its manifest only | `0626` |
| A modern envelope without the version header is rejected | `0610` |
| Known-tool failures are tool errors, not protocol errors | `0611` |
| Empty prompt and resource primitives are kept | `0618` |
| No built-in authentication | `0601` |
| `thorondor` and `orchestrator` are in the default Host allowlist | `0613`, reason not recorded |
| MCP Python SDK 2.x | `0624`, reason not recorded |
| `stateless_http=True` | `0609`; the reason is in the review of the first release, item MCP-2 |
| Two stdio routes exist | `0619`, reason for keeping both not recorded |
| The legacy 2025 handshake is kept | `0614`, reason not recorded |
| Whitespace is trimmed on `mcp-` headers | `0615`, reason not recorded |
| Zero-TTL private cache hints | `0616`, reason not recorded |
| `web_fetch` is annotated as not read-only | `0617`, reason not recorded |
| The byte limit covers the whole MCP result, counted with ASCII escaping | `0612`; the reason for the escaping is not recorded |
| Unknown checks in mixed scenarios fail closed, and wildcards are refused | `0627`, reason not recorded |
| Gate warnings do not block, and unexplained informational warnings do | `0627`, reason not recorded |
| Pins are held in both JSON and Python constants | `0628`, reason not recorded |
| Alpha runner version, exact Node version, `--ignore-scripts`, and `setup-node` pinned by commit | `0628`, reason not recorded |

From `research/orchestrator.md`:

| Candidate | Record, or the reason for none |
|---|---|
| REST and MCP call one pipeline function | `0603` |
| `/search` kept as an alias of `/v1/search` | `0604` |
| Empty results return 200 with a reason | `search` (02), record `0131`; `search-response.md` states it |
| Liveness-only `/health` | `0600` |
| Closed reason codes | `0605` |
| No first-party authentication; endpoints stay internal behind the operator's proxy | `0601` |
| Deadlines cancel the pending work | `0608` |
| No queue, vector corpus, scheduler, browser actions or second persistence backend | `0623` for schedules, webhooks and browser actions; the queue is `site-crawl` (04), the corpus is `search` (02) |
| At most 4 URLs per fetch | None: one value among the bounds of `0606`; its reason is not recorded |
| Crawl jobs kept out of MCP | `site-crawl` (04), record `0301` |

From `research/thorondor-cli.md`:

| Candidate | Record, or the reason for none |
|---|---|
| `thorondor-mcp` is a thin proxy over the REST routes | `0602` |
| The CLI must not import `orchestrator/` | `0602` |
| The proxy duplicates the tool signatures, and tests keep them equal | `0602` |
| Contracts and MCP result handling shared by the image and the CLI live in two root modules | `0602`; the reason for the two modules is not recorded |
| `web_fetch` is annotated as not read-only, and cache hints are private with a zero lifetime | `0616`, `0617` |
| The deployment polls a local-only `/health` | `0600`; the polling is `configurator` (08) |

Choices found in the code or in the first review that the notes do not list: `0606`, `0607`, `0620`, `0621`, `0622`.
