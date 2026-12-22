# References

Question → the material that answers it. The documents of this repository come first, and external material last.

## This repository

| Question | Material |
|---|---|
| What does a term mean? | [Glossary](../../GLOSSARY.md) |
| Why does the system behave as it does? | [Decision records](../adr/README.md) |
| What can a person do with the command and the dashboard? | [User stories](stories.md) |
| How does a person start the stack and try a search? | [README.md](../../README.md#start-it) |
| How is a change proved against the running system? | [Verification playbook](../agents/verify.md) |
| What does each quality check verify, and where does it run? | [Quality checks](engineering/quality-checks.md) |
| Which search engines does Thorondor use, and how is one added? | [Discovery and engines](search/discovery-and-engines.md#sources) |
| What does a code in `stats.reason` mean? | [Degraded modes](search/degraded-modes.md#empty-responses) |
| How are `document_id` and `evidence_id` computed? | [Evidence identity](search/evidence-identity.md) |
| How is the recovery of a crawl job proved? | `bash scripts/test-crawl-jobs-compose.sh`, described in [Job storage and recovery](site-crawl/job-storage-and-recovery.md#verification) |
| What does `POST /chunk` accept and return? | [Chunk request and response](chunking/chunk-request-and-response.md) |
| When does a change to chunking need a new strategy version, and how are the golden files regenerated? | [Strategy versions and golden files](chunking/strategy-versions-and-golden-files.md) |
| Which checks decide whether a URL is requested, and where do they run? | [Address policy](url-safety/address-policy.md) |
| Which services can reach the crawler, and how does it reach target sites? | [Networks](url-safety/networks.md) |
| Which fields, statuses and errors does the interface have? | [Agent interface](agent-interface/README.md#topics); a running orchestrator serves its OpenAPI document at `/openapi.json` |
| Which model mode is active, and why? | [Model modes](configurator/model-modes.md) |
| Which file of an agent client does the dashboard change? | [Agent client wiring](configurator/agent-client-wiring.md#entries) |
| Which images does an installation without a checkout run? | [Managed project](configurator/managed-project.md#images) |
| What does `thorondor uninstall` delete? | [Installation and removal](configurator/installation-and-removal.md#remove) |
| What does an environment variable do, and what is its default? | [Configuration](deployment/configuration.md) |
| What must a model server speak? | [Model servers](deployment/model-servers.md#endpoint-contracts) |
| Why does a stack not start, or why is a search degraded? | [Troubleshooting](deployment/troubleshooting.md) |
| Which third-party version runs, for which platforms, and what was checked about it? | [Upstream components](deployment/upstream-components.md) |
| Which third-party components does Thorondor use, under which licenses, and where do the chunking algorithm and its splitter come from? | [Third-party notices](../../THIRD-PARTY-NOTICES.md) |
| How is a weakness reported? | [Security policy](../../SECURITY.md#reporting-a-vulnerability) |

## External material

| Question | Material |
|---|---|
| What does the MCP specification say? | Revision `2026-07-28`, at `https://modelcontextprotocol.io/specification/2026-07-28`; what this repository shows is in [MCP protocol](agent-interface/mcp-protocol.md) |
| Which MCP SDK does Thorondor use? | The package [`mcp`](https://pypi.org/project/mcp/), at the version that `orchestrator/requirements.txt` and `pyproject.toml` pin |
| Which MCP conformance scenarios exist? | The [conformance project](https://github.com/modelcontextprotocol/conformance/tree/42652fa94e5797dab97380c765564ecb2d4ccbbe) at the pinned commit; the ones Thorondor runs are in [MCP conformance](agent-interface/mcp-conformance.md) |
| What does the robots standard say? | [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309); what Thorondor's parser does is in [Robots policy](site-crawl/robots-policy.md) |
| Which engineering rules do all repositories of the organization share? | The standards in `FeanorsCodeSL/feanors-dev-environment` (organization members only), which [Engineering](engineering/README.md#what-it-owns) links. Every link to that repository uses the commit `5d1d8010de938ac5260cf751e39528129a5c0a43` |
