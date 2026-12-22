# Quality checks
[Engineering](README.md) · [System specification](../README.md)

This page owns what each quality check of the repository verifies and where it runs. Read it before you change a check, a workflow, or a file that a check compares. The commands to run before you finish a change are the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference).

## Where each check runs

| Check | By hand | In a workflow |
|---|---|---|
| [Release guard](#release-guard), with the [lock check](#lock-check), the documentation checker and the [egress check](#egress-check) | Gate 1 | Job `release-guard` of `release-guard`, job `validate` of `publish-images` |
| Service suites and configurator suite | Gate 1 | Job `test` of `release-guard`, job `validate` of `publish-images` |
| `python -m compileall` over `orchestrator`, `semantic-chunking-service`, `ssrf-proxy` and `thorondor_cli` | No | Job `test` of `release-guard`, job `validate` of `publish-images` |
| Compose renders of the bundled-models and llama.cpp stacks | Gate 1 | Job `test` of `release-guard` |
| Compose render of the production slice | Gate 1 | Job `test` of `release-guard`, job `validate` of `publish-images` |
| MCP conformance profile | [Agent interface](../agent-interface/README.md) | Job `mcp-conformance` of `release-guard` |
| [Ruff](#ruff) | Gate 1 | None |
| [SonarQube](#sonarqube) | `scripts/sonar.ps1`, which needs the owner's authorization | Job `scan` of `SonarQube` |

## Release guard

`scripts/check-release-guard.sh` and `scripts/check-release-guard.ps1` stop at the first failed rule with a nonzero exit code and print `Release guard passed.` at the end. They need Python and the Docker CLI with Compose, start no container, and take the interpreter from the variable `PYTHON`.

The guard verifies, in this order:

1. No Compose file or environment template of the root uses the tag `:latest` or an interpolation with a fallback value, such as `${NAME:-value}`.
2. `docker-compose.yml` does not build SearXNG and pins Crawl4AI by digest.
3. `docker-compose.production.yml` builds nothing. `.env.production.example` names the first-party images of this project by tag or digest and pins SearXNG and Crawl4AI by digest.
4. The Dockerfiles of the orchestrator, the chunking service and `ssrf-proxy` have a `USER` instruction.
5. The [lock check](#lock-check) passes.
6. `scripts/docs/check_knowledge_base.py` passes. [Documentation governance](../../DOCUMENTATION_GOVERNANCE.md#enforcement) says what it fails on.
7. `scripts/deploy.ps1` and `scripts/deploy.sh` compare the health status with `ok`, and the deploy and smoke scripts name neither `/livez` nor `/healthz`.
8. The [files copied into the configurator](README.md#files-copied-into-the-configurator) match their sources, and `thorondor_cli/assets/docker-compose.yml` builds nothing.
9. The [egress check](#egress-check) passes on the managed stack and on the production slice.
10. The install scripts install this repository with `uv tool install` and do not contain the word `checkout`.
11. `scripts/install.sh` parses with `sh -n`.
12. The [egress check](#egress-check) passes on `docker-compose.yml` with the overlay that `write_host_endpoints_overlay` in `thorondor_cli/state.py` generates.

The two scripts apply the same rules and differ in how they run:

| | `check-release-guard.sh` | `check-release-guard.ps1` |
|---|---|---|
| Used by the workflows | Yes | No |
| Interpreter without `PYTHON` | `python3` | `python` |
| Working directory | Changes to the repository root itself | Must be started from the repository root |
| `sh -n scripts/install.sh` | A syntax error fails the guard | Runs only when `sh` is on `PATH`, and a syntax error is printed without failing the guard |
| A forbidden tag or fallback value | Prints every matching line | Prints the first matching line |

Change a rule in both scripts in the same commit.

## Lock check

`scripts/check_requirement_locks.py` checks `orchestrator/` and `semantic-chunking-service/`:

- `requirements.lock` and `requirements-dev.lock` exist and are not empty.
- Each package that `requirements.txt` names is in `requirements.lock`, and each package that `requirements.txt` or `requirements-dev.txt` names is in `requirements-dev.lock`, at the declared version when one is declared.
- The `Dockerfile` contains the text `requirements.lock`.

It reads `name` and `name[extra]`, each with an optional `==version` and an optional marker after `;`. Any other form, such as `name>=1.0`, stops it with an error. It does not check indirect dependencies, `pyproject.toml` or `uv.lock`.

`test_repository_requirement_locks_match_sources_and_dockerfiles` in `thorondor_cli/tests/test_requirement_locks.py` runs the same check inside the configurator suite.

## Egress check

`scripts/check_compose_egress.py` reads one rendered Compose configuration from standard input and verifies the networks, the environment and the container hardening of the crawler, and the health check of SearXNG. [URL safety](../url-safety/README.md) owns the rules. The guard renders three configurations: `thorondor_cli/assets/docker-compose.yml`, `docker-compose.production.yml`, and `docker-compose.yml` with the generated overlay. It does not render `docker-compose.llamacpp.yml`.

## Ruff

`python -m ruff check thorondor_cli` applies the rule groups `E`, `F`, `I`, `UP`, `B` and `ASYNC` with a line length of 100, as `[tool.ruff]` in `pyproject.toml` sets them. The scope is `thorondor_cli/`; the other Python folders do not pass these rules. No workflow and no release guard runs Ruff, and no check runs a formatter or a type checker.

## Workflows

`.github/workflows/release-guard.yml` runs on every push and every pull request, with Python 3.13:

| Job | Installs | Runs |
|---|---|---|
| `release-guard` | The `thorondor` package | `scripts/check-release-guard.sh` |
| `test` | The package with its `dev` extra and both development locks | `compileall`, the three suites, and the Compose renders of the bundled-models, llama.cpp and production stacks |
| `mcp-conformance` | The same as `test`, and the runner that `tools/mcp-conformance/package-lock.json` pins | `scripts/run-mcp-conformance.py`; the job uploads the evidence even when the run fails |

The `validate` job of `.github/workflows/publish-images.yml` runs the Bash release guard, `compileall`, the three suites and the production render before any image is built. [Deployment](../deployment/README.md) owns the rest of that workflow.

`.github/workflows/sonar.yml` runs on a push to the branch `dev` and by hand.

## SonarQube

The workflow and `scripts/sonar.ps1` do the same analysis:

1. Run `semantic-chunking-service/tests` and `orchestrator/tests` under `coverage` and write `coverage.xml`.
2. Run the SonarScanner CLI with `sonar-project.properties` and wait for the quality gate. A failed gate fails the run.

- `sonar-project.properties` analyzes `orchestrator`, `semantic-chunking-service/chunking`, `ssrf-proxy` and `scripts`. It leaves `thorondor_cli` out, and `scripts` does not count for coverage.
- Both read the server and the token from `SONAR_HOST_URL` and `SONAR_TOKEN` and stop when one is missing. The script reads the process environment first and then the user environment.
- The workflow downloads the scanner. The script needs `sonar-scanner` on `PATH` or in the folder that `SONAR_SCANNER_HOME` names.
- `scripts/sonar.ps1 -SkipTests` skips step 1 and sends the `coverage.xml` that is already there.
- The script has no Bash version. It replaces the analysis on the server, so it is a [human-gated sweep](../../agents/verify.md#human-gated-full-sweeps).

## Limits

- No check starts the stack: the renders prove that Compose accepts a file, not that a service runs. The [live checks](../../agents/verify.md#fast-per-ticket--per-bug-live-checks) cover that.
- No workflow runs `scripts/test-crawl-jobs-compose.sh`, the deploy scripts or the smoke scripts.

## Decision

- [0902: Services install complete dependency locks](../../adr/0902-complete-dependency-locks.md)
- [0903: SonarQube analyzes pushes to `dev` on the organization's own runner](../../adr/0903-sonarqube-on-dev.md)
- [0905: The release guard runs the documentation checker](../../adr/0905-release-guard-checks-documentation.md)
