# The install scripts install the command with uv from the Git repository

A person installs both commands with one line. The scripts install `uv` when it is missing and run `uv tool install --force` with the address of the Git repository. The plan took this form from the installer of another command of the same company, which it mirrors, and named no other reason.

Governs [Configurator](../specification/configurator/README.md), [Installation and removal](../specification/configurator/installation-and-removal.md), `scripts/install.sh` and `scripts/install.ps1`.
