# Secrets
[Deployment](README.md) · [System specification](../README.md)

Which secrets the stacks use, where they are stored, who creates them and how to replace one. Read this page before you add a key or start a stack without the deploy scripts. The [configuration](configuration.md) page lists each variable.

## Secrets in use

| Secret | Used for | Created by |
|---|---|---|
| `SEARXNG_SECRET` | SearXNG's `server.secret_key` | The deploy scripts, when it is blank |
| `CRAWL4AI_API_KEY` | The orchestrator sends it to Crawl4AI, which requires it as `CRAWL4AI_API_TOKEN` | The deploy scripts, when it is blank |
| `EMBEDDING_API_KEY`, `RERANKER_API_KEY`, `LLM_API_KEY` | Bearer tokens of your own model endpoints | You |
| `SEARXNG_API_KEY`, `CHUNKER_API_KEY` | Bearer tokens for a server that checks them. The bundled `searxng` and `chunker` services do not | You |
| `SONAR_TOKEN` | Upload of the analysis by `scripts/sonar.ps1` | You, in the shell |
| `GITHUB_TOKEN` | Push of the images and the release by `publish-images` | GitHub Actions |

## Rules

- A secret lives in `.env` in the project folder, or in the shell. `.gitignore` excludes `.env`, `.env.local`, `.env.llamacpp`, `.env.production` and `secrets.env`.
- A secret is never committed. The `.env*.example` templates are committed, so they keep every secret blank.
- `docker compose config` prints the resolved values, secrets included. Use `docker compose config -q` where the output is kept.

## Flow

1. A deploy script copies `.env.example` to `.env` when `.env` does not exist.
2. For `SEARXNG_SECRET` and `CRAWL4AI_API_KEY`, it keeps a value that is set and writes a random one over a blank or missing one. PowerShell encodes 32 random bytes as base64 and removes `+`, `/` and `=`; Bash keeps up to 48 letters and digits of 48 random bytes in base64.
3. Compose passes `SEARXNG_SECRET` to `searxng`, and `CRAWL4AI_API_KEY` to `crawl4ai` and the orchestrator.

The [configurator](../configurator/README.md) generates the same two values when it saves a project.

## Limits

- `docker compose up` without a script, and the [production slice](production-slice.md), generate nothing. Set both values before the first start.
- With a blank `CRAWL4AI_API_KEY`, Crawl4AI listens only inside its own container ([upstream components](upstream-components.md#crawl4ai)). It reports healthy, and every page read fails.

## Replace a secret

1. Blank `SEARXNG_SECRET` or `CRAWL4AI_API_KEY` in `.env`, or write the new value of another key.
2. Run the deploy script again, or `docker compose up -d` with the env files, Compose files and profile of the running stack. Compose recreates the containers whose environment changed; `docker compose restart` keeps the old value.

A deploy script run is needed when the value was blanked, because only the script generates one.
