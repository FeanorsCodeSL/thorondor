# A save generates a service secret only when it is blank

`SEARXNG_SECRET` and `CRAWL4AI_API_KEY` are blank in the template. A save from the dashboard fills each one that is blank with a random value and never replaces one that has a value. The SearXNG secret follows the format of `scripts/deploy.ps1`, 32 random bytes in base64 without `+`, `/` and `=`, so that both routes write the same kind of value; the Crawl4AI key is 64 hexadecimal characters. The reason for this choice was not recorded.

Governs [Configurator](../specification/configurator/README.md), [Settings files](../specification/configurator/settings-files.md), `thorondor_cli/secret.py` and `thorondor_cli/state.py`.
