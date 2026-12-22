# A deployment waits for the process and then runs one live search

A deployment has to know two things: that the orchestrator is running, and that a search works from end to end. The `Deploy` screen asks them separately. It polls `/health`, which reports only the process of the orchestrator, and then sends exactly one live search and checks its result. The rejected alternative is a health check that also searches: polling it sent repeated queries to the public search engines, which can lead them to limit or block the network they come from.

Governs [Configurator](../specification/configurator/README.md), [Deployment from the dashboard](../specification/configurator/stack-deployment.md) and `thorondor_cli/deploy.py`.
