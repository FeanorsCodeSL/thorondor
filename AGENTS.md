# Thorondor agent guide

Thorondor is a self-hosted service that gives agents live web search, page fetching, site mapping and site crawling, and returns cited evidence over REST and MCP. This file routes agents. [README.md](README.md) is the overview for people, and [CLAUDE.md](CLAUDE.md) imports this file for Claude Code.

## Route by need

| Need | Read first |
|---|---|
| Find a document by need | [docs/README.md](docs/README.md) |
| What a capability owns and how it behaves | [System specification](docs/specification/README.md) |
| Which capability owns a source path | [Implementation map](docs/specification/implementation.md) |
| The guide, source and tests for a task | [Repository navigation map](docs/REPO_NAVIGATION_MAP.md) |
| Start, check and stop the stack | [Full stack check](docs/agents/verify.md#full-stack) |
| What a term means | [Glossary](GLOSSARY.md) |
| Why the system behaves as it does | [Decision records](docs/adr/README.md) |
| What a change must update, and where each kind of fact lives | [Documentation governance](docs/DOCUMENTATION_GOVERNANCE.md) |

## Workflow

- Before editing: read the owning capability's `README.md` and topic, the row for your change in [Engineering](docs/specification/engineering/README.md#your-change), and the decisions listed under the capability's `Architectural decisions`.
- Before finishing a ticket: update the documents the review triggers name and run `python scripts/docs/check_knowledge_base.py`. The review triggers are in [Documentation governance](docs/DOCUMENTATION_GOVERNANCE.md#review-triggers).

## Engineering standards

The conventions and the rules to read for each kind of change: [Engineering](docs/specification/engineering/README.md).

## Agent workflow

- Issue tracker and plans layout: [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md)
- Triage classifications: [docs/agents/triage-labels.md](docs/agents/triage-labels.md)
- Domain vocabulary and decision records: [docs/agents/domain.md](docs/agents/domain.md)
- Live verification playbook: [docs/agents/verify.md](docs/agents/verify.md)
