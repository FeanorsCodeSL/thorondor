# SonarQube analyzes pushes to `dev` on the organization's own runner

`.github/workflows/sonar.yml` runs the coverage suites and the SonarQube scan on a push to the branch `dev` or when a person starts it, on a runner that the organization operates and that supplies `SONAR_HOST_URL` and `SONAR_TOKEN` in its environment. Pull requests and pushes to `main` get no analysis. `scripts/docs/check_knowledge_base.py` is left out: it is a byte-identical copy whose original belongs to another repository, so a remark on it cannot be resolved here. The reason for the choice of the branch and the runner was not recorded.

Governs [Engineering](../specification/engineering/README.md), [Quality checks](../specification/engineering/quality-checks.md), `.github/workflows/sonar.yml`, `scripts/sonar.ps1` and `sonar-project.properties`.
