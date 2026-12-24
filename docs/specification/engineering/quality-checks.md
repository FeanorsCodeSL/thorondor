# Quality checks
[Engineering](README.md) · [System specification](../README.md)

This page owns what each quality check of the repository verifies and where it runs. Read it before you change a check, a workflow, or a file that a check compares. The commands to run before you finish a change are the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference).

## Where each check runs

| Check | By hand | In a workflow |
|---|---|---|
| [Release guard](#release-guard), with the [Compose parity check](#compose-parity-check), the [lock check](#lock-check), the documentation checker and the [egress check](#egress-check) | Gate 1 | Job `release-guard` of `release-guard`, job `validate` of `publish-images` |
| Orchestrator suite and configurator suite | Gate 1 | Job `test` of `release-guard`, job `validate` of `publish-images` |
| `python -m compileall` over `orchestrator` and `thorondor_cli` | No | Job `test` of `release-guard`, job `validate` of `publish-images` |
| Compose renders of the base and llama.cpp stacks | Gate 1 | Job `test` of `release-guard` |
| Compose render of the production slice | Gate 1 | Job `test` of `release-guard`, job `validate` of `publish-images` |
| MCP conformance profile | [Agent interface](../agent-interface/README.md) | Job `mcp-conformance` of `release-guard` |
| Container runtime smoke check and Trivy `0.76.2` vulnerability scan (`HIGH,CRITICAL`, fixable only) | No | Job `image-scan` of `release-guard`, job `images` of `publish-images` (both `linux/amd64` and `linux/arm64` before pushing) |
| [Ruff](#ruff) | Gate 1 | Job `prepare` of `propose-updates` |
| [SonarQube](#sonarqube) | `scripts/sonar.ps1`, which needs the owner's authorization | Job `scan` of `SonarQube` |
| [Endurance check](../../agents/verify.md#endurance-check) of a running deployment | `scripts/endurance.py`, which needs the owner's authorization | No |

The job `prepare` of `propose-updates` also runs the release guard, both suites and the three Compose renders, on the versions it proposes ([update proposals](#update-proposals)).

## Release guard

`scripts/check-release-guard.sh` and `scripts/check-release-guard.ps1` stop at the first failed rule with a nonzero exit code and print `Release guard passed.` at the end. They need Python and the Docker CLI with Compose, start no container, and take the interpreter from the variable `PYTHON`.

The guard verifies, in this order:

1. No Compose file or environment template of the root uses the tag `:latest` or an interpolation with a fallback value, such as `${NAME:-value}`.
2. `docker-compose.yml` does not build SearXNG and pins Crawl4AI by digest. `.env.example` pins SearXNG by digest.
3. `docker-compose.production.yml` builds nothing. `.env.production.example` names `THORONDOR_ORCHESTRATOR_IMAGE` by tag or digest and pins SearXNG and Crawl4AI by digest.
4. `orchestrator/Dockerfile` has a `USER` instruction, excludes `orchestrator/tests/`, `orchestrator/fakes.py`, `orchestrator/mcp_conformance_profile.py` and `scripts/` from its `COPY` instructions, and `.dockerignore` excludes `orchestrator/fakes.py` and `orchestrator/tests`.
5. The [Compose parity check](#compose-parity-check) (`scripts/check_compose_parity.py`) passes.
6. The [lock check](#lock-check) passes.
7. `scripts/docs/check_knowledge_base.py` passes. [Documentation governance](../../DOCUMENTATION_GOVERNANCE.md#enforcement) says what it fails on.
8. `scripts/deploy.ps1` and `scripts/deploy.sh` compare the health status with `ok`, and the deploy, deploy-llamacpp and smoke scripts name neither `/livez` nor `/healthz`.
9. The [files copied into the configurator](README.md#files-copied-into-the-configurator) match their sources, and `thorondor_cli/assets/docker-compose.yml` builds nothing.
10. The [egress check](#egress-check) passes on the managed stack, the `llamacpp-models` stack and the production slice.
11. The install scripts install this repository with `uv tool install` and do not contain the word `checkout`.
12. `scripts/install.sh` parses with `sh -n`.
13. The [egress check](#egress-check) passes on `docker-compose.yml` with the overlay that `write_host_endpoints_overlay` in `thorondor_cli/state.py` generates.

The two scripts apply the same rules and differ in how they run:

| | `check-release-guard.sh` | `check-release-guard.ps1` |
|---|---|---|
| Used by the workflows | Yes | No |
| Interpreter without `PYTHON` | `python3` when runnable, else `python` | `python` |
| Working directory | Changes to the repository root itself | Resolves paths relative to the script root |
| `sh -n scripts/install.sh` | A syntax error fails the guard | Runs when `sh` is on `PATH` and fails on non-zero exit |
| A forbidden tag or fallback value | Prints every matching line | Prints the first matching line |

Change a rule in both scripts in the same commit.

## Compose parity check

`scripts/check_compose_parity.py` parses `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml` (via `PyYAML` when available, or `docker compose config --no-interpolate --no-path-resolution --format json`) and enforces exact structural equality across every service, environment map, network, volume, healthcheck, dependency, capability, tmpfs and limit except the three allowlisted fields in [Files copied into the configurator](README.md#files-copied-into-the-configurator). `orchestrator/tests/test_compose_egress.py` covers both positive parity and negative drift cases.

## Lock check

`scripts/check_requirement_locks.py` checks `orchestrator/`:

- `requirements.lock` and `requirements-dev.lock` exist and are not empty.
- Each package that `requirements.txt` names is in `requirements.lock`, and each package that `requirements.txt` or `requirements-dev.txt` names is in `requirements-dev.lock`, at the declared version when one is declared.
- The `Dockerfile` contains the text `requirements.lock`.

It reads `name` and `name[extra]`, each with an optional `==version` and an optional marker after `;`. Any other form, such as `name>=1.0`, stops it with an error. It does not check indirect dependencies, `pyproject.toml` or `uv.lock`.

`test_repository_requirement_locks_match_sources_and_dockerfiles` in `thorondor_cli/tests/test_requirement_locks.py` runs the same check inside the configurator suite.

## Egress check

`scripts/check_compose_egress.py` reads one rendered Compose configuration from standard input and verifies the networks, the environment and the container hardening of the crawler, the non-internal network attachment of the control peer, and the health check of SearXNG. [URL safety](../url-safety/README.md) owns the rules. The guard renders four configurations: `thorondor_cli/assets/docker-compose.yml`, `docker-compose.yml` with `docker-compose.llamacpp.yml` (`--profile llamacpp-models`), `docker-compose.production.yml`, and `docker-compose.yml` with the generated host overlay.

## Ruff

`python -m ruff check thorondor_cli` applies the rule groups `E`, `F`, `I`, `UP`, `B` and `ASYNC` with a line length of 100, as `[tool.ruff]` in `pyproject.toml` sets them. The scope is `thorondor_cli/`; the other Python folders do not pass these rules. Of the workflows only `propose-updates` runs Ruff, the release guard does not, and no check runs a formatter or a type checker.

## Workflows

`.github/workflows/release-guard.yml` runs on every push and every pull request, with Python 3.13:

| Job | Installs | Runs |
|---|---|---|
| `release-guard` | The `thorondor` package | `scripts/check-release-guard.sh` |
| `test` | The package with its `dev` extra and `orchestrator/requirements-dev.lock` | `compileall`, both suites, and the Compose renders of the base, llama.cpp and production stacks |
| `mcp-conformance` | The same as `test`, and the runner that `tools/mcp-conformance/package-lock.json` pins | `scripts/run_mcp_conformance.py`; the job uploads the evidence even when the run fails |
| `image-scan` | Docker and SHA-256-verified Trivy `0.76.2` | Builds `orchestrator/Dockerfile`, checks non-root read-only startup, absence of `pip`/`ensurepip`, and `/health`, and fails on fixable `HIGH` or `CRITICAL` vulnerabilities |

The `validate` job of `.github/workflows/publish-images.yml` runs the Bash release guard, `compileall`, both suites and the production render before any image is built, and its `images` job runs the read-only runtime check and Trivy `0.76.2` scan on both `linux/amd64` and `linux/arm64` before pushing. [Deployment](../deployment/README.md) owns the rest of that workflow.

`.github/workflows/sonar.yml` runs on a push to the branch `dev` and by hand. `.github/workflows/propose-updates.yml` has [its own section](#update-proposals).

## Update proposals

`.github/workflows/propose-updates.yml` looks for newer versions and opens one Draft pull request with all of them. It never merges. [Upgrades](../deployment/upgrades.md#accept-an-update-proposal) says how a person accepts one.

| Start | Base branch | Head branch |
|---|---|---|
| Mondays at 05:17 UTC, or by hand. GitHub offers both only for the workflow file on the default branch | `dev` | `updates/dev` |
| A push to `test/update-proposal`, to test the workflow | `test/update-proposal` | `updates/test` |

### What the script does

`scripts/propose_updates.py update` changes files only after every request and every resolution succeeded. A failure exits `1` and changes nothing.

| Part | New version | Changed in |
|---|---|---|
| Direct Python packages | The newest set that `uv` resolves for the orchestrator and the `thorondor` package together, with today's pins as the lower limit and without pre-releases | `orchestrator/requirements.txt`, `==` and `>=` in `pyproject.toml` |
| Locks | The same set. A lock with equal versions keeps its text | `orchestrator/requirements.lock`, `orchestrator/requirements-dev.lock`, `uv.lock` |
| Python base image | The digest of the tag `3.13-slim` | Every tracked file that names the image by digest, except Markdown, lock files, `docs/`, `plans/` and `.github/workflows/` |
| SearXNG | The digest of the tag `latest`, whose image label has the dated version. It is the default of new deployments; a running one [updates SearXNG itself](../deployment/upgrades.md#let-searxng-update-itself) | The same |
| Crawl4AI | The highest tag `<major>.<minor>.<patch>` | The same |
| llama.cpp | The highest tag `server-v<major>.<minor>.<patch>` | The same, tag and digest |

- An image whose version is lower than the pinned one, or a pre-release, is not proposed. An indirect package can become older when a new direct one requires it; the proposal marks it `older`.
- The text of the proposal has each change, the facts of [upstream components](../deployment/upstream-components.md) and [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md) to confirm for each changed image, and the lines of the documents that name an old version. The script changes no document.
- It lists newer versions of the GitHub Actions, the MCP conformance runner and Node.js, and of a direct package that its range or another package holds back. These need work by hand.
- `scripts/propose_updates.py results` writes the results of the checks into that text.

### What the workflow does

1. The job `prepare` has read access only. It runs the script, installs the new locks and runs the checks. A failed check does not stop it: the proposal says which one failed. The text goes to the job summary, and the text and the patch to the artifact `update-proposal`.
2. Without a change, `prepare` succeeds and the run ends there.
3. The job `publish` applies the patch to the base commit, replaces the head branch and opens the pull request, or refreshes the open one. When the last commit of the open pull request is not from the workflow, `publish` fails and leaves the branch as it is.

A proposal is made with `GITHUB_TOKEN`, so its `release-guard` run [waits for an approval](../deployment/upstream-components.md#github). A person starts it, with the MCP conformance profile, by selecting "Approve workflows to run" on the pull request.

### Prerequisites

| Setting | Where | Without it |
|---|---|---|
| "Allow GitHub Actions to create and approve pull requests" | The Actions settings of the organization | `publish` pushes the branch, then fails and names the setting |
| The same | The Actions settings of the repository, which can turn it on only when the organization does | The same |
| `refs/heads/updates/**` is excluded from the rule that restricts who changes branches | The rulesets of the repository | `publish` fails at the push and names the rule |

The pattern `updates/**` covers one level, so the name of a head branch has no further `/`.

In each case the job summary and the artifact keep the proposal.

## SonarQube

The workflow and `scripts/sonar.ps1` do the same analysis:

1. Run `orchestrator/tests` under `coverage` and write `coverage.xml`.
2. Run the SonarScanner CLI with `sonar-project.properties` and wait for the quality gate. A failed gate fails the run.

- `sonar-project.properties` analyzes `orchestrator` and `scripts`. It leaves `thorondor_cli` out, and `scripts/docs/check_knowledge_base.py`, because that file is a byte-identical copy whose original belongs to another repository. `scripts` does not count for coverage.
- Both read the server and the token from `SONAR_HOST_URL` and `SONAR_TOKEN` and stop when one is missing. The script reads the process environment first and then the user environment.
- The workflow downloads the scanner. The script needs `sonar-scanner` on `PATH` or in the folder that `SONAR_SCANNER_HOME` names.
- `scripts/sonar.ps1 -SkipTests` skips step 1 and sends the `coverage.xml` that is already there.
- The script has no Bash version. It replaces the analysis on the server, so it is a [human-gated sweep](../../agents/verify.md#human-gated-full-sweeps).

## Limits

- No check starts the stack: the renders prove that Compose accepts a file, not that a service runs. The [live checks](../../agents/verify.md#fast-per-ticket--per-bug-live-checks) cover that.
- `orchestrator/tests/test_smoke_scripts.py` tests the deploy and smoke scripts against local stubs; no workflow runs live searches against public search engines.

## Decision

- [0902: Services install complete dependency locks](../../adr/0902-complete-dependency-locks.md)
- [0903: SonarQube analyzes pushes to `dev` on the organization's own runner](../../adr/0903-sonarqube-on-dev.md)
- [0905: The release guard runs the documentation checker](../../adr/0905-release-guard-checks-documentation.md)
- [0912: Updates arrive as one weekly proposal](../../adr/0912-updates-arrive-as-one-weekly-proposal.md)
