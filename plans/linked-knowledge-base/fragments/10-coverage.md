# Ticket 10: coverage

Line numbers are those of commit `c831736`. Target pages are relative to `docs/`.

## Legacy passages

| Passage | Outcome | Target or reason |
|---|---|---|
| `AGENTS.md:1-10` | dropped | The product overview is in the root `README.md` and `AGENTS.md`, rewritten by ticket 01 |
| `AGENTS.md:12-17` | moved | `specification/implementation.md` |
| `AGENTS.md:18-21` | dropped | `docs/architecture/` is converted, and `docs/plans/` and `docs/reviews/` do not exist |
| `AGENTS.md:60-70` | moved | `agents/verify.md`, `specification/engineering/quality-checks.md`. Deploy and smoke commands belong to Deployment |
| `AGENTS.md:71` | dropped | The integration it describes does not exist |
| `AGENTS.md:72-75` | linked | `agents/verify.md` |
| `AGENTS.md:75-77` | moved | `specification/engineering/README.md`, "Files copied into the configurator", corrected: the guard does not compare the base Compose file |
| `AGENTS.md:79-82` | dropped | The integration it describes does not exist |
| `AGENTS.md:84-90` | moved | `specification/engineering/README.md`, "Python code", "Pipeline seams" and "Scope of a change" |
| `AGENTS.md:92-95` | moved | `DOCUMENTATION_GOVERNANCE.md`. The rule about `docs/reviews/` is dropped because the folder does not exist |
| `AGENTS.md:114-131` | moved | `DOCUMENTATION_GOVERNANCE.md`, "Ownership" |
| `AGENTS.md:133-138` | moved | `specification/engineering/README.md`, "Scope of a change" |
| `AGENTS.md:140-146` | moved | `specification/engineering/README.md`, "Tests" |
| `AGENTS.md:148-154` | moved | `specification/engineering/README.md`, "Commits and pull requests" |
| `AGENTS.md:164` | moved | "never commit secrets": `specification/engineering/README.md`, "Commits and pull requests". The license check of models belongs to Deployment |
| `CONTRIBUTING.md:1-5` | dropped | The overview is in the root `README.md` |
| `CONTRIBUTING.md:7-22` | linked | `agents/verify.md`, "Prerequisites", which also installs the `dev` extra that the configurator suite needs |
| `CONTRIBUTING.md:24-40` | moved | `agents/verify.md`, Gate 1; `specification/engineering/quality-checks.md` names Ruff, which the passage did not |
| `CONTRIBUTING.md:42-45` | moved | `specification/engineering/README.md`, "Scope of a change" |
| `CONTRIBUTING.md:45-46` | linked | Deployment, through the row "An environment variable" of `specification/engineering/README.md` |
| `CONTRIBUTING.md:47-50` | moved | `specification/engineering/README.md`, "Contracts" |
| `CONTRIBUTING.md:52-57` | moved | `DOCUMENTATION_GOVERNANCE.md`, "Review triggers". The rule about `docs/reviews/` is dropped because the folder does not exist |
| `CONTRIBUTING.md:59-63` | moved | `specification/engineering/README.md`, "Commits and pull requests" |
| `README.md:48` | moved | `specification/implementation.md`; `specification/engineering/quality-checks.md` for the check scripts |
| `README.md:56` | dropped | `docs/plans/` does not exist |
| `README.md:873-898` | moved | `agents/verify.md`, Gate 1, which adds the configurator suite; `specification/engineering/quality-checks.md` for SonarQube |
| `docs/architecture/deployment.md:84-85` | moved | `specification/engineering/quality-checks.md`, "Egress check", corrected: the guard does not render the llama.cpp stack |
| `docs/architecture/deployment.md:269-270` | moved | The claim that the deploy and smoke scripts are continuous-integration entry points is corrected in `specification/engineering/quality-checks.md`, "Limits". Deployment owns the scripts |
| `docs/architecture/dependencies.md:73-80` | moved | `specification/engineering/README.md`, "Dependencies and locks". The advice on an SBOM is in `THIRD-PARTY-NOTICES.md:70-72` |
| `docs/architecture/dependencies.md:112-121` | moved | `specification/engineering/quality-checks.md`, which adds the two workflows and the job that the table leaves out |
| `docs/architecture/security.md:109` | linked | Last sentence only, what the guard rejects: `specification/engineering/quality-checks.md`, "Egress check", which links URL safety |

## Decision candidates

| Candidate | Record or reason for none |
|---|---|
| Pipeline stages behind Protocols (orchestrator note) | `0900` |
| Discovery sits behind the `SearchDiscovery` interface (searxng note) | `0900`, merged |
| Reference projects under AGPL are read, never copied (orchestrator note) | `0901` |
| Crawl4AI is an upstream image consumed over HTTP and never vendored or built (scripts note) | `0901` for the source. The image belongs to ticket 09 |
| Services install complete locks, base images are pinned by digest, and model revisions and hashes are pinned (scripts note) | `0902` for the locks. The image and model pins belong to ticket 09 |
| Sonar runs on a self-hosted runner, only for `dev` (scripts note) | `0903`, reason not recorded |
| Comments are removed from code (deleted plan `docs/plans/remove-comments-from-code.md`, `git show 5de8c9e^:<path>`), in no note | `0904` |
| The release guards run the documentation checker (`investigation.md`, "Quality command") | `0905` |
| Alpha runner version, exact Node version, `--ignore-scripts` and `setup-node` pinned by commit in `.github/workflows/release-guard.yml` (mcp-conformance note) | None here: ticket 07 owns MCP conformance |
| First-party containers run as a non-root user, and Compose uses no fallback values (scripts note) | None here: ticket 09 owns both, and the release guard only checks them |
