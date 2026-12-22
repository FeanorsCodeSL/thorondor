# Documentation

Routes by need. Every page is reachable from [AGENTS.md](../AGENTS.md); [README.md](../README.md) is the overview for people.

## Find your way

| If you need to… | Start here |
|---|---|
| Learn what a capability owns and how it behaves | [System specification](specification/README.md) |
| Find the capability that owns a source path | [Implementation map](specification/implementation.md) |
| Find the guide, source and tests for a task | [Repository navigation map](REPO_NAVIGATION_MAP.md) |
| Find the material that answers a question | [References](specification/references.md) |
| Know why the system behaves as it does | [Decision records](adr/README.md) |
| Look up a term | [Glossary](../GLOSSARY.md) |

## Call Thorondor

| If you need to… | Start here |
|---|---|
| Call Thorondor and read its answer | [REST routes](specification/agent-interface/rest-routes.md), [request fields](specification/agent-interface/request-fields.md), [MCP tools](specification/agent-interface/mcp-tools.md) |
| Give an agent instructions for the web tools | The skill [thorondor-web-search](../.agents/skills/thorondor-web-search/SKILL.md) |
| Connect a client over standard input and output | [Stdio routes](specification/agent-interface/stdio-routes.md) |
| Know what a status code or an error means | [Errors and status codes](specification/agent-interface/errors-and-status-codes.md) |
| Know what the outcome of a fetched URL means and whether to retry | [Fetch outcomes](specification/page-fetch/fetch-outcomes.md) |
| Know what a search returns when a service is down | [Degraded modes](specification/search/degraded-modes.md) |
| Check that a passage quotes its page exactly | [Evidence identity](specification/search/evidence-identity.md) |
| Split a text into chunks without the rest of the pipeline | [Chunking](specification/chunking/README.md) |

## Run Thorondor

| If you need to… | Start here |
|---|---|
| Know what a person can do with the `thorondor` command and dashboard | [User stories](specification/stories.md) |
| Know every command, option, screen and key of the configurator | [Configurator](specification/configurator/README.md#surface) |
| Install or remove the `thorondor` command | [Installation and removal](specification/configurator/installation-and-removal.md) |
| Use your own embedding or reranker server from the dashboard | [Endpoints and host overlay](specification/configurator/endpoints-and-host-overlay.md) |
| Connect Claude Code, Codex or OpenCode | [Agent client wiring](specification/configurator/agent-client-wiring.md) |
| Start, check, upgrade or repair a stack | [Deployment](specification/deployment/README.md) |
| Look up an environment variable | [Configuration](specification/deployment/configuration.md) |
| Know who can reach the service before you publish its port | [Access](specification/agent-interface/access.md) |
| Know which networks a container joins and which port is published | [Networks](specification/url-safety/networks.md) |
| Know why a URL is refused, or change that rule | [Address policy](specification/url-safety/address-policy.md), [domain lists](specification/url-safety/domain-lists.md) |
| Turn on, inspect or clear the page cache | [Page cache](specification/page-fetch/page-cache.md), [cache maintenance command](specification/page-fetch/cache-maintenance.md) |
| Run crawl jobs, or know why one process owns the job database | [Job storage and recovery](specification/site-crawl/job-storage-and-recovery.md) |
| Follow one request through the logs | [Logging and request IDs](specification/agent-interface/logging-and-request-ids.md) |

## Change Thorondor

| If you need to… | Start here |
|---|---|
| Contribute a change | [Contributing](../CONTRIBUTING.md) |
| Change code the way this repository expects | [Engineering](specification/engineering/README.md) |
| Know which documents a change must update | [Review triggers](DOCUMENTATION_GOVERNANCE.md#review-triggers) |
| Know where a kind of fact is kept | [Ownership](DOCUMENTATION_GOVERNANCE.md#ownership) |
| Know what each quality check verifies and where it runs | [Quality checks](specification/engineering/quality-checks.md) |
| Track, triage or verify work | [Issue tracker](agents/issue-tracker.md), [triage labels](agents/triage-labels.md), [verification playbook](agents/verify.md) |

## Policies

| If you need to… | Start here |
|---|---|
| Report a weakness, or know which versions get fixes | [Security policy](../SECURITY.md) |
| Know which third-party components Thorondor uses, and their licenses | [Third-party notices](../THIRD-PARTY-NOTICES.md) |
| Know how contributors treat each other | [Code of conduct](../CODE_OF_CONDUCT.md) |
