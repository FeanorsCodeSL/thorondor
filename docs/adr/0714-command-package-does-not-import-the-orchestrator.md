# The command package does not import the orchestrator

`thorondor_cli/` is installed on a person's computer, while `orchestrator/` runs in a container with the libraries of the search pipeline. The package therefore imports nothing from `orchestrator/`: it reads the list of required keys from the packaged environment templates and shares names, limits and tool descriptions through the root modules `thorondor_contracts.py` and `thorondor_mcp.py`. The rejected alternative, importing the orchestrator, would install the heavy dependencies of the pipeline on that computer.

Governs [Configurator](../specification/configurator/README.md), [Managed project](../specification/configurator/managed-project.md) and `thorondor_cli/`.
