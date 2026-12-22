# Smoke check
[Deployment](README.md) · [System specification](../README.md)

What `scripts/smoke.ps1` and `scripts/smoke.sh` prove about a running stack. Read this page before you run one: it starts containers and sends live searches to public search engines.

## Flow

1. Run `docker compose up -d` with the selected Compose files and profile. The check therefore starts a stopped stack, and with other files than the deployment used it changes the running one.
2. Request `/health` every 2 seconds, at most 90 times, until `status` is `ok`.
3. Send one search, `what changed in the EU AI Act timeline in 2025`, with a `token_budget` of 4000. Print the request and the response.
4. Fail unless every condition holds:
   - `passages` is not empty and `citations` is present;
   - `stats.reranked` is `true`;
   - `stats.tokens_returned` is at most the `token_budget`;
   - the passages, titles or URLs contain `AI Act`, in any letter case.

A successful check proves that discovery, crawling, chunking and reranking work together. It does not read `stats.embedding_degraded`, so it also passes when the embedding server is unreachable and the chunks come from the fallback of [chunking](../chunking/README.md).

## Investigation mode

`-Investigation` in PowerShell, or `INVESTIGATION=true` in Bash, replaces the search of step 3 with two searches about J. Robert Oppenheimer that use the `research` profile, the second with a budget of 8000 tokens. The conditions of step 4 apply with the text `Oppenheimer`, and two more are added:

- `stats.url_diagnostics` is not empty;
- in the second search, when `stats.chunks_produced` is at least 50, `stats.chunks_sent_to_reranker` is smaller than it.

## Limits

- `smoke.ps1` takes the same parameters as `deploy.ps1`, with `-Investigation` in place of `-SkipSmoke`. `smoke.sh` takes the [shell variables](configuration.md#scripts-and-host-programs) and one Compose file.
- `smoke.ps1` copies `.env.example` to `.env` when `.env` is missing, but generates no secret. `smoke.sh` creates no file.
- With the profile `bundled-models` the check fails at `stats.reranked`, because the pinned server rejects the rerank request ([model servers](model-servers.md#bundled-text-embeddings-inference)).
- No workflow runs the check.

## Decision

- [The deploy and smoke scripts stay beside the dashboard](../../adr/0805-scripts-beside-the-dashboard.md)
