# Uninstall deletes the Compose volumes

`thorondor uninstall` removes a deployment completely: it runs `docker compose down --volumes --remove-orphans`, which also deletes the volume with the page cache and the crawl jobs, and then deletes the project folder. `--keep-tool` keeps the command and changes nothing about the data. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Installation and removal](../specification/configurator/installation-and-removal.md) and `thorondor_cli/app.py`.
