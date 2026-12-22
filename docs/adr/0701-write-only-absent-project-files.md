# The command writes only the files a managed project lacks

Every command that opens a managed project compares it with the packaged files. It writes the ones that are absent and never replaces one that exists, not even when the installed package carries a newer copy. Edits a person made to a project file stay, and an existing project keeps its Compose file and its image tags after the command is installed again. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Managed project](../specification/configurator/managed-project.md) and `thorondor_cli/project.py`.
