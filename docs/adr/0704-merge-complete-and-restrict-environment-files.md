# A save merges, completes and restricts the environment files

The dashboard changes a few keys of an environment file that holds many more, some of them set by hand. A save therefore starts from the existing file, keeps every key it does not change, adds each key of the template that is missing, and sets the file mode to `0600`. The file is completed because the settings loader of the orchestrator rejects a missing key, so an optional key is written blank instead of being left out. The plan required that a key is never dropped and that the file is created with mode `0600`, and gave no further reason for either.

Governs [Configurator](../specification/configurator/README.md), [Settings files](../specification/configurator/settings-files.md) and `thorondor_cli/envfile.py`.
