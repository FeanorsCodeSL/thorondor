# Documentation governance

The rules every page of this repository follows, the documents each kind of change updates, where each kind of fact is kept, and the check that enforces them.

## Principles

1. **One hand-edited home per fact.** A page links to the page that owns a fact instead of restating it.
2. **Two registers.** [README.md](../README.md) and the story sentences and acceptance criteria of the product contracts are written for the user. Every other page is written for agents: exact paths, symbols, commands and values, one reading per sentence.
3. **Scope first.** The first lines of a page say what it owns and when to read it.
4. **Current truth only.** Outside `docs/adr/`, `CHANGELOG.md` and `plans/`, a page describes the system as it is, in the present tense, with no earlier behavior, work status, unbuilt work or dates.
5. **The code is the authority.** A statement that contradicts the code, configuration or tests is corrected. Code that looks wrong is described as it behaves and reported as a finding; a documentation change never changes code.
6. **Every decision behind today's behavior has a record** in [docs/adr/](adr/README.md). Work history gets none, and a decision about unbuilt work stays in its plan. A superseded record is deleted once its replacement summarizes what was rejected and every link points to the replacement. Each capability numbers its records in the block that [docs/adr/README.md](adr/README.md) gives, and numbers are never reused.
7. **Weaknesses stay private.** This repository is public. A defect that someone could exploit is reported as the [security policy](../SECURITY.md#reporting-a-vulnerability) says and is described on no page.

## Review triggers

Update these documents in the same change as the code. A capability's documents are its `README.md` and its topics.

| Change | Documents to update |
|---|---|
| A behavior or rule of a capability | The capability's topic, and `How it behaves` and `Outcomes to preserve` in its `README.md` |
| A REST route, its fields, status codes or error body | The `Surface` table and the topics of [Agent interface](specification/agent-interface/README.md), and the capability the route reaches |
| An MCP tool, its input, its annotations or its results | [Agent interface](specification/agent-interface/README.md), and `.agents/skills/thorondor-web-search/SKILL.md` when an agent calls the tool differently |
| The MCP protocol revision or the conformance profile | [Agent interface](specification/agent-interface/README.md), and [references.md](specification/references.md) when a linked revision changes |
| A request limit, a deadline, a health answer or a log field | [Agent interface](specification/agent-interface/README.md) |
| The contract of `POST /chunk`, a strategy version or a golden file | [Chunking](specification/chunking/README.md) and its topic |
| An environment variable, its default or its validation | [configuration.md](specification/deployment/configuration.md), and the capability whose behavior the variable changes |
| A Compose file, service, port or volume | [Deployment](specification/deployment/README.md) |
| A network of the crawler, an address rule or a domain rule | [URL safety](specification/url-safety/README.md), and [SECURITY.md](../SECURITY.md) when a boundary it states changes |
| A SearXNG engine or setting | [Search](specification/search/README.md) |
| An image pin, a published image or the release workflow | [Deployment](specification/deployment/README.md), and [upstream-components.md](specification/deployment/upstream-components.md) with a new `Last verified:` line for a third-party image |
| A third-party component or model added, replaced or removed, or a license that changes | [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md), and the capability that uses it |
| A `thorondor` command, option or dashboard screen | The `Surface` table of [Configurator](specification/configurator/README.md), the feature's product contract, and [stories.md](specification/stories.md) when the feature is new |
| A deploy or smoke script | [Deployment](specification/deployment/README.md) |
| An install script | [Configurator](specification/configurator/README.md) |
| A step of the start route: a deploy script, the model download, a prerequisite or a port | [README.md](../README.md), and the [full stack check](agents/verify.md#full-stack) |
| A test suite, a check script, a convention or a workflow | [Engineering](specification/engineering/README.md), and the [Gate 1 commands](agents/verify.md#gate-1-deterministic-checks-reference) when a command changes |
| A verification command or live check | [docs/agents/verify.md](agents/verify.md) |
| A new source folder or file outside the mapped paths | A row in [implementation.md](specification/implementation.md) and in [REPO_NAVIGATION_MAP.md](REPO_NAVIGATION_MAP.md) |
| A new capability | Its folder and `README.md`, a row in the [capability list](specification/README.md#capabilities), and its rows in [implementation.md](specification/implementation.md) and [REPO_NAVIGATION_MAP.md](REPO_NAVIGATION_MAP.md) |
| A new or changed term | [GLOSSARY.md](../GLOSSARY.md) |
| A decision that explains today's behavior | A record in `docs/adr/` with a number of the capability's block, listed in [docs/adr/README.md](adr/README.md) and under the capability's `Architectural decisions` |
| A kind of change this table does not name | A new row in this table |

## Ownership

| Kind of fact | Owning location |
|---|---|
| What Thorondor does for a person, and how a person starts it | [README.md](../README.md) |
| What a capability owns, how it behaves, its entry points and the outcomes to preserve | The capability's `README.md` and topics under [docs/specification/](specification/README.md) |
| Status codes, error bodies and field tables of every route of the orchestrator and every tool | [Agent interface](specification/agent-interface/README.md) |
| Status codes, error bodies and field tables of the chunking service | [Chunk request and response](specification/chunking/chunk-request-and-response.md) |
| Names, defaults and validation of environment variables | [configuration.md](specification/deployment/configuration.md) |
| Generation, storage and rotation of secrets | [Deployment](specification/deployment/README.md) |
| Network topology and egress | [URL safety](specification/url-safety/README.md) |
| Evidence identity | [Search](specification/search/README.md) |
| Which capability owns a source path | [implementation.md](specification/implementation.md) |
| Terms | [GLOSSARY.md](../GLOSSARY.md) |
| Why the system behaves as it does | [docs/adr/](adr/README.md) |
| Conventions, tests and the rules to read for a change | [Engineering](specification/engineering/README.md) |
| Rules shared across the organization's repositories | Their own repository, linked from `docs/agents/` and [Engineering](specification/engineering/README.md) at the commit that [references.md](specification/references.md) records, and marked "organization members only" |
| User stories and acceptance criteria | The product contracts that [stories.md](specification/stories.md) indexes; only [Configurator](specification/configurator/README.md) has contracts |
| Tracker, triage and verification procedure | [domain.md](agents/domain.md), [issue-tracker.md](agents/issue-tracker.md), [triage-labels.md](agents/triage-labels.md) and [verify.md](agents/verify.md) |
| Names, licenses and origin of third-party components | [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md) |
| Facts about third-party images and models that this repository cannot check | [upstream-components.md](specification/deployment/upstream-components.md), listed under `external_state` in `docs/knowledge-base.json`, with a `Last verified: YYYY-MM-DD` line |
| Supported versions, and how to report a weakness | [SECURITY.md](../SECURITY.md) |
| How to contribute, and how contributors treat each other | [CONTRIBUTING.md](../CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md) |
| The working documents of an active effort | `plans/<slug>/`, as [issue-tracker.md](agents/issue-tracker.md#plans) describes |

## Enforcement

`scripts/check-release-guard.sh` and `scripts/check-release-guard.ps1` run `python scripts/docs/check_knowledge_base.py`, configured by `docs/knowledge-base.json`, and fail when it fails. The workflows `release-guard` and `publish-images` run the Bash script, and the [Gate 1 commands](agents/verify.md#gate-1-deterministic-checks-reference) name the checker and both scripts.

The checker fails on broken links and anchors, broken heading structure, trailing whitespace and tab indentation, pages unreachable from [AGENTS.md](../AGENTS.md), router and skeleton gaps, missing capability sections and topic breadcrumbs, unmapped source paths, malformed or unlisted decision records, history words and dates, missing `Last verified:` lines, unknown story citations, malformed contracts and links to generated copies. Whether a claim matches the code stays a review task.
