# Settings files
[Configurator](README.md) · [System specification](../README.md)

This page owns how a save changes `.env` and `.env.llamacpp`, and which keys the `Search/crawl` screen edits. Read it before you change `thorondor_cli/envfile.py`, `persist_env_changes` in `thorondor_cli/state.py` or `thorondor_cli/tui/screens/search_settings.py`. The meaning and the default of each key are in [Deployment](../deployment/README.md).

## Flow

The `Mode`, `Endpoints` and `Search/crawl` screens save through `persist_env_changes`:

1. Read the template and the existing `.env`.
2. Combine them: the template, then the existing values, then the values of the [mode](model-modes.md), then the values of the form.
3. Fill `SEARXNG_SECRET` and `CRAWL4AI_API_KEY` when they are blank. A value that is not blank is kept.
4. In mode `llamacpp`, stop when a model file is missing. No file is written.
5. Write `.env`: the keys of the template in its order, then every other key the file had. In mode `llamacpp`, also write `.env.llamacpp`.
6. Write the [host overlay](endpoints-and-host-overlay.md) when the embedding endpoint needs it.
7. Read the files again and return to the dashboard.

A save that fails writes `Cannot save:` and the reason on the screen, which stays open. The `Mode` screen instead [downloads the missing model files](model-download.md) and saves again.

## File format

- A value with white space, `#` or a quote is written in double quotes, with `\` and `"` escaped. Reading removes the quotes and a trailing comment.
- A save sets the file mode to `0600`. An error of that call is ignored, and the test checks the mode on POSIX systems only.
- `.env` of a new managed project is a copy of the template. Both generated secrets are blank in it until the first save.

## Search/crawl screen

The form shows and saves these keys as text: `ORCHESTRATOR_HOST`, `ORCHESTRATOR_PORT`, `DEFAULT_TOKEN_BUDGET`, `MAX_URLS`, `CRAWL_CONCURRENCY`, `CRAWL_PER_HOST_CONCURRENCY`, `CRAWL_TIMEOUT_S`, `CRAWL_RESPECT_ROBOTS_TXT`, `CRAWLER_USER_AGENT`, `CRAWLER_ROBOTS_USER_AGENT`, `SITE_DEFAULT_DELAY_S`, `SITE_MAX_JITTER_S`, `SITE_MAX_COOLDOWN_S`, `ROBOTS_CACHE_TTL_S`, `MAX_ROBOTS_BYTES`, `MAX_SITEMAP_BYTES`, `MAX_SITEMAP_ENTRIES`, `MAX_SITEMAP_DOCUMENTS`, `DOMAIN_ALLOWLIST`, `DOMAIN_BLOCKLIST` and `ALLOWLIST_ONLY`.

It keeps the mode and the endpoints of the project. In mode `llamacpp` it therefore fails while a model file is missing.

## Limits

- A save does not check the values. The [configuration checks](configuration-checks.md) report some of the wrong ones afterwards.
- A save writes only `KEY=value` lines, so the comments of `.env` are lost.
- A saved value reaches the containers at the next deployment. The dashboard restarts nothing.
- Every other key is edited in the file itself.

## Decision

- [A save merges, completes and restricts the environment files](../../adr/0704-merge-complete-and-restrict-environment-files.md)
- [A save generates a service secret only when it is blank](../../adr/0706-generate-a-service-secret-only-when-blank.md)
