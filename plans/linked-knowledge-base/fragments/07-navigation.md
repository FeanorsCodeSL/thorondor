# Navigation rows of agent-interface

## docs/README.md

| If you need to… | Start here |
|---|---|
| Call Thorondor and read its answer | [REST routes](specification/agent-interface/rest-routes.md), [Request fields](specification/agent-interface/request-fields.md), [MCP tools](specification/agent-interface/mcp-tools.md) |
| Know what a status code or an error means | [Errors and status codes](specification/agent-interface/errors-and-status-codes.md) |
| Connect a client over standard input and output | [Stdio routes](specification/agent-interface/stdio-routes.md) |
| Know who can reach the service before you publish its port | [Access](specification/agent-interface/access.md) |
| Follow one request through the logs | [Logging and request IDs](specification/agent-interface/logging-and-request-ids.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the rows "Change a REST route, an MCP tool, an error, a request limit or a log line" and "Change the MCP conformance run".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a REST route, a status code or an error body | [REST routes](specification/agent-interface/rest-routes.md), [Errors and status codes](specification/agent-interface/errors-and-status-codes.md) | `orchestrator/app.py` | `orchestrator/tests/test_app_rest.py`, `orchestrator/tests/test_crawl_job_api.py` |
| Change a field, a default or a limit of a request or response | [Request fields](specification/agent-interface/request-fields.md) and the response pages of [Agent interface](specification/agent-interface/README.md#topics) | `orchestrator/models.py`, `thorondor_contracts.py` | `orchestrator/tests/test_models.py`, `orchestrator/tests/test_phase0_compatibility.py`, `thorondor_cli/tests/test_mcp_proxy.py` |
| Add or change an outcome code | [Outcome codes](specification/agent-interface/outcome-codes.md) | `orchestrator/models.py`, `orchestrator/outcome_codes.py` | `orchestrator/tests/test_outcome_codes.py` |
| Change an MCP tool or its result | [MCP tools](specification/agent-interface/mcp-tools.md) | `orchestrator/mcp_server.py`, `thorondor_mcp.py`, `thorondor_cli/mcp_proxy.py` | `orchestrator/tests/test_mcp.py`, `thorondor_cli/tests/test_mcp_proxy.py` |
| Change how `/mcp` or a stdio route speaks the protocol | [MCP protocol](specification/agent-interface/mcp-protocol.md), [Stdio routes](specification/agent-interface/stdio-routes.md) | `orchestrator/app.py`, `orchestrator/mcp_server.py`, `thorondor_cli/mcp_proxy.py` | `orchestrator/tests/test_mcp_wire.py`, `thorondor_cli/tests/test_mcp_proxy_wire.py` |
| Change a byte limit, the slots, a deadline or cancellation | [Request limits](specification/agent-interface/request-limits.md) | `orchestrator/resource_policy.py`, `orchestrator/app.py` | `orchestrator/tests/test_resource_policy.py`, `orchestrator/tests/test_app_rest.py` |
| Change a log line or the request ID | [Logging and request IDs](specification/agent-interface/logging-and-request-ids.md) | `orchestrator/observability.py` | `orchestrator/tests/test_observability.py` |
| Run or change the MCP conformance check | [MCP conformance](specification/agent-interface/mcp-conformance.md) | `tools/mcp-conformance/`, `scripts/run-mcp-conformance.py`, `scripts/evaluate-mcp-conformance.py`, `orchestrator/mcp_conformance_profile.py` | `orchestrator/tests/test_mcp_conformance_profile.py` |

## docs/specification/README.md

The capability row is correct as it is. A sentence for a journey that ends in an error: a request that cannot run returns a [closed code](agent-interface/errors-and-status-codes.md), and a page that fails inside a request returns an [outcome code](agent-interface/outcome-codes.md).

## docs/specification/implementation.md

No new row. The 14 source paths of this capability are mapped.

## docs/specification/references.md

| Question | Material |
|---|---|
| Which fields, statuses and errors does the interface have? | [Agent interface](agent-interface/README.md#topics); a running orchestrator serves the OpenAPI document at `/openapi.json` |
| What does the MCP specification say? | Revision `2026-07-28` at `https://modelcontextprotocol.io/specification/2026-07-28`; what this repository shows is in [MCP protocol](agent-interface/mcp-protocol.md) |
| Which MCP SDK does Thorondor use? | [`mcp` 2.1.0](https://pypi.org/project/mcp/2.1.0/) |
| Which MCP conformance scenarios exist? | The [conformance project](https://github.com/modelcontextprotocol/conformance/tree/a9896553900a2ef61787b57adfcbbe936a8ab1f9) at the pinned commit; the ones Thorondor runs are in [MCP conformance](agent-interface/mcp-conformance.md) |

The address of the MCP specification is inline code because `KB-HISTORY` reports the date inside a link.

## docs/adr/README.md

Paste this group under `## Agent interface`.

- [`/health` reports only its own process](0600-health-reports-only-its-own-process.md)
- [No built-in authentication, and loopback by default](0601-no-built-in-authentication-and-loopback-by-default.md)
- [`thorondor-mcp` is a REST proxy with shared contracts](0602-thorondor-mcp-is-a-rest-proxy-with-shared-contracts.md)
- [REST and MCP run the same operation](0603-rest-and-mcp-run-the-same-operation.md)
- [Contracts are versioned and change only by addition](0604-contracts-are-versioned-and-change-only-by-addition.md)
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
- [`web_fetch` is not annotated as read-only](0617-web-fetch-is-not-annotated-as-read-only.md)
- [Prompts and resources stay empty and lists send no notification](0618-prompts-and-resources-stay-empty-and-lists-send-no-notification.md)
- [An in-process stdio server exists beside the proxy](0619-an-in-process-stdio-server-exists-beside-the-proxy.md)
- [One request ID follows a request through every service](0620-one-request-id-follows-a-request-through-every-service.md)
- [Logs are JSON with listed fields and a hashed query](0621-logs-are-json-with-listed-fields-and-a-hashed-query.md)
- [Web content is labeled as untrusted](0622-web-content-is-labeled-as-untrusted.md)
- [No schedules, notifications, webhooks or browser actions](0623-no-schedules-notifications-webhooks-or-browser-actions.md)
- [The MCP Python SDK 2 serves the protocol](0624-the-mcp-python-sdk-2-serves-the-protocol.md)
- [The conformance claim covers only the tool server](0625-the-conformance-claim-covers-only-the-tool-server.md)
- [A conformance run is judged from its own manifest](0626-a-conformance-run-is-judged-from-its-own-manifest.md)
- [An unknown conformance check fails the run](0627-an-unknown-conformance-check-fails-the-run.md)
- [The conformance tools are pinned exactly and twice](0628-the-conformance-tools-are-pinned-exactly-and-twice.md)

Record `0301` of `site-crawl` states that crawl jobs are offered over REST only, so this block has no record of its own for it. Record `0623` states for the whole service what `0235` states for watches and `0302` for crawl jobs; each gives a reason of its own.

## docs/specification/stories.md

None: this capability has no product contract.
