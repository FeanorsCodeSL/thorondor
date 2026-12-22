# The deploy and smoke scripts stay beside the dashboard

The dashboard of the `thorondor` command configures, starts and checks a stack in one Python program, which covers what the deploy and smoke scripts do. The scripts stay in the repository: they are the entry points for non-interactive use, and the dashboard is the interactive one. The reason is that automation needs a path without a user interface, and keeping the scripts adds no duplication beyond what already existed.

Governs [Deployment](../specification/deployment/README.md), [Deploy scripts](../specification/deployment/deploy-scripts.md), [Smoke check](../specification/deployment/smoke-check.md), [Configurator](../specification/configurator/README.md), `scripts/deploy.ps1`, `scripts/deploy.sh`, `scripts/deploy-llamacpp.ps1`, `scripts/deploy-llamacpp.sh`, `scripts/smoke.ps1` and `scripts/smoke.sh`.
