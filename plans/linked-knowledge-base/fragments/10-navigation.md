# Ticket 10: rows for the shared pages

Links are relative to the target page of each heading.

## docs/README.md

| If you need to… | Start here |
|---|---|
| Know what each quality check verifies and where it runs | [Quality checks](specification/engineering/quality-checks.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the row "Change a convention, a shared test fake, a quality check or a workflow".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change a convention, a pipeline seam or a shared test fake | [Engineering](specification/engineering/README.md) | `orchestrator/interfaces.py`, `orchestrator/types.py`, `orchestrator/fakes.py` | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_mcp.py` |
| Change a quality check or a workflow | [Quality checks](specification/engineering/quality-checks.md) | `scripts/check-release-guard.sh`, `scripts/check-release-guard.ps1`, `scripts/check_requirement_locks.py`, `scripts/sonar.ps1`, `.github/workflows/release-guard.yml`, `.github/workflows/sonar.yml` | `thorondor_cli/tests/test_requirement_locks.py`, `orchestrator/tests/test_compose_egress.py`, both release guards |
| Change a dependency | [Dependencies and locks](specification/engineering/README.md#dependencies-and-locks) | `orchestrator/requirements.txt`, `semantic-chunking-service/requirements.txt` and the lock files beside them, `pyproject.toml` | `thorondor_cli/tests/test_requirement_locks.py`, `python scripts/check_requirement_locks.py` |

## docs/specification/README.md

No new row: the capability list already names Engineering.

## docs/specification/implementation.md

The paths that `source_areas` matches already have their rows. These root files are outside `source_areas`; the rows are optional.

| Source path | Capability |
|---|---|
| `pyproject.toml` | [Engineering](engineering/README.md) |
| `uv.lock` | [Engineering](engineering/README.md) |
| `sonar-project.properties` | [Engineering](engineering/README.md) |

## docs/specification/references.md

| Question | Material |
|---|---|
| Which engineering rules do all repositories of the organization share? | [Engineering standards](https://github.com/FeanorsCodeSL/feanors-dev-environment/blob/5d1d8010de938ac5260cf751e39528129a5c0a43/docs/engineering/README.md) (organization members only). `5d1d8010de938ac5260cf751e39528129a5c0a43` is the pin of every link to `FeanorsCodeSL/feanors-dev-environment` |
| What does each quality check verify, and where does it run? | [Quality checks](engineering/quality-checks.md) |

## docs/adr/README.md

### Rows under the heading "Engineering"

- [Pipeline stages sit behind Protocol interfaces](0900-pipeline-stages-behind-protocols.md)
- [No source comes from Wigolo, Firecrawl, SearXNG or Crawl4AI](0901-no-source-from-reference-projects.md)
- [Services install complete dependency locks](0902-complete-dependency-locks.md)
- [SonarQube analyzes pushes to `dev` on the organization's own runner](0903-sonarqube-on-dev.md)
- [Code carries no explanatory comments](0904-no-explanatory-comments.md)
- [The release guard runs the documentation checker](0905-release-guard-checks-documentation.md)

## docs/specification/stories.md

No row: this capability has no product contract.
