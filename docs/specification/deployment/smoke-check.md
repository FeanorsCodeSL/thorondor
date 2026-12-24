# Smoke check
[Deployment](README.md) · [System specification](../README.md)

What `scripts/smoke.ps1` and `scripts/smoke.sh` prove about a running stack. Read this page before you run one: it starts containers and sends live searches to public search engines.

## Flow

Both scripts accept repeatable Compose files, env files, profile (`llamacpp-models` by default, or empty for BYO), `HEALTH_URL` and `SEARCH_URL`, matching the [deploy scripts](deploy-scripts.md#options-on-both-platforms). `scripts/smoke.sh` is tracked with executable mode `100755`.

1. Run `docker compose up -d` with the selected env files, Compose files and profile, failing immediately on non-zero exit.
2. Request `/health` every 2 seconds, at most 90 times, until `status` is `ok`.
3. Send one search, `what changed in the EU AI Act timeline in 2025`, with a `token_budget` of 4000. Print the request and the response.
4. Fail unless every condition holds:
   - `passages` is not empty and `citations` is present;
   - `stats.reranked` is `true`;
   - `stats.tokens_returned` is at most the `token_budget`;
   - the passages, titles or URLs contain `AI Act`, in any letter case.

A successful check proves that discovery, crawling, chunking and reranking work together. It does not read `stats.embedding_degraded`, so it also passes when the embedding server is unreachable and the chunks come from the fallback of [chunking](../chunking/README.md).

## Investigation mode

`-Investigation` in PowerShell, or `--investigation` / `INVESTIGATION=true` in Bash, replaces the search of step 3 with two searches about J. Robert Oppenheimer that use the `research` profile, the second with a budget of 8000 tokens. The conditions of step 4 apply with the text `Oppenheimer`, and two more are added:

- `stats.url_diagnostics` is not empty;
- in the second search, when `stats.chunks_produced` is strictly greater than 50 (`> 50`), `stats.chunks_sent_to_reranker` is smaller than `stats.chunks_produced`. Responses with 50 or fewer chunks pass without prefilter reduction because the prefilter caps at 50 candidates ([Search](../search/passage-selection-and-reranking.md)).

## Limits

- `smoke.ps1` copies `.env.example` or `.env.llamacpp.example` when listed in `-EnvFiles` and absent, but generates no secret. `smoke.sh` creates no file.
- `orchestrator/tests/test_smoke_scripts.py` tests both Bash and PowerShell smoke boundary conditions at 49, 50 and 51 chunks against a local stub HTTP server; no CI workflow runs live searches against public search engines.

## Decision

- [The deploy and smoke scripts stay beside the dashboard](../../adr/0805-scripts-beside-the-dashboard.md)
