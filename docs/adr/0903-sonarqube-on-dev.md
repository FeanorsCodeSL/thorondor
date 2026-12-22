# SonarQube analyzes pushes to `dev` on the organization's own runner

`.github/workflows/sonar.yml` runs the coverage suites and the SonarQube scan on a push to the branch `dev` or when a person starts it, on a runner that the organization operates and that supplies `SONAR_HOST_URL` and `SONAR_TOKEN` in its environment. Pull requests and pushes to `main` get no analysis. The reason for this choice was not recorded.

Governs [Engineering](../specification/engineering/README.md), [Quality checks](../specification/engineering/quality-checks.md), `.github/workflows/sonar.yml`, `scripts/sonar.ps1` and `sonar-project.properties`.
