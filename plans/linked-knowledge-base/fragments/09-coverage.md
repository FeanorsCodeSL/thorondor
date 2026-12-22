# Coverage of ticket 09

Legacy lines are those of commit `c831736`. A capability name in the third column means that its `README.md` or topics own the passage.

## Legacy passages

| Legacy passage | Status | Target page or reason |
|---|---|---|
| `docs/architecture/deployment.md:1-24` | moved | `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/model-servers.md`. The count of six services and the need for GPU access are corrected |
| `docs/architecture/deployment.md:25-45` | moved | `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/model-servers.md`, `docs/specification/deployment/deploy-scripts.md`. The claim that the scripts work on a fresh checkout is corrected; the dashboard's download belongs to configurator |
| `docs/architecture/deployment.md:47-76` | moved | `docs/specification/deployment/production-slice.md`, `docs/specification/deployment/images-and-releases.md`. The named consumer is dropped |
| `docs/architecture/deployment.md:78-85` | linked | url-safety owns the networks; the Docker versions are in `docs/specification/deployment/upstream-components.md` |
| `docs/architecture/deployment.md:87-97` | dropped | Integration recipe of another product |
| `docs/architecture/deployment.md:99-110` | linked | page-fetch and site-crawl own the cache and the jobs; the volume is in `docs/specification/deployment/compose-stacks.md`, the single replica in `docs/specification/deployment/production-slice.md` |
| `docs/architecture/deployment.md:112-114` | dropped | Wrong: `.env.production.example` repeats shared keys. `docs/specification/deployment/configuration.md` lists them |
| `docs/architecture/deployment.md:116-128` | linked | page-fetch owns the cache maintenance command |
| `docs/architecture/deployment.md:130-137` | moved | `docs/specification/deployment/compose-stacks.md` (commands without a script) |
| `docs/architecture/deployment.md:139-151` | moved | `docs/specification/deployment/configuration.md` |
| `docs/architecture/deployment.md:153` | linked | agent-interface owns the loopback binding; the variable is in `docs/specification/deployment/configuration.md` |
| `docs/architecture/deployment.md:155-157` | moved | `docs/specification/deployment/secrets.md` |
| `docs/architecture/deployment.md:159-161` | moved | `docs/specification/deployment/configuration.md`, `docs/specification/deployment/upstream-components.md`; page-fetch and site-crawl own the crawler identity |
| `docs/architecture/deployment.md:163-179` | moved | `docs/specification/deployment/configuration.md`, `docs/specification/deployment/production-slice.md`. Crawl4AI's URL is the same in every template; the claim that the file changes it is dropped |
| `docs/architecture/deployment.md:181-183` | moved | `docs/specification/deployment/configuration.md`. The claim that Compose checks every variable is corrected |
| `docs/architecture/deployment.md:185-222` | linked | configurator |
| `docs/architecture/deployment.md:223-250` | linked | agent-interface; `MAX_RESPONSE_BODY_BYTES` of `thorondor-mcp` is in `docs/specification/deployment/configuration.md` |
| `docs/architecture/deployment.md:252-267` | moved | `docs/specification/deployment/model-servers.md`; configurator owns the generated file |
| `docs/architecture/deployment.md:269-270` | moved | `docs/specification/deployment/deploy-scripts.md` and record 0805. No workflow runs the scripts |
| `docs/architecture/deployment.md:272-302` | moved | `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/deploy-scripts.md`; agent-interface owns the meaning of `/health` |
| `docs/architecture/deployment.md:304-310` | linked | page-fetch |
| `docs/architecture/deployment.md:312-340` | moved | `docs/specification/deployment/deploy-scripts.md`. Corrected: the parameters differ, the URL comes from `.env`, a failing Compose command does not stop `deploy.ps1`, and missing files start a download |
| `docs/architecture/deployment.md:342-374` | moved | `docs/specification/deployment/smoke-check.md`. Investigation mode replaces the standard search; it does not add to it |
| `docs/architecture/deployment.md:376-388` | moved | `docs/specification/deployment/upgrades.md`, without the keys of one past version |
| `docs/architecture/deployment.md:390-408` | moved | `docs/specification/deployment/images-and-releases.md`, `docs/specification/deployment/upgrades.md` |
| `docs/architecture/deployment.md:410-432` | moved | `docs/specification/deployment/upgrades.md`. `pull` does not update a digest |
| `docs/architecture/deployment.md:434-436` | moved | `docs/specification/deployment/secrets.md` |
| `docs/architecture/deployment.md:438-447` | moved | `docs/specification/deployment/model-servers.md`, `docs/specification/deployment/upstream-components.md`. The name of one device is dropped |
| `docs/architecture/deployment.md:449-453` | linked | agent-interface owns exposure and access control |
| `docs/architecture/deployment.md:454` | moved | `docs/specification/deployment/secrets.md` |
| `docs/architecture/deployment.md:455-456` | linked | url-safety |
| `docs/architecture/deployment.md:457` | moved | `docs/specification/deployment/secrets.md`. Corrected: the bundled chunking service and SearXNG do not check a key |
| `docs/architecture/deployment.md:458` | linked | agent-interface owns logging |
| `docs/architecture/deployment.md:459` | moved | `docs/specification/deployment/compose-stacks.md` |
| `docs/architecture/deployment.md:460` | linked | agent-interface |
| `docs/architecture/deployment.md:461` | moved | `docs/specification/deployment/compose-stacks.md` |
| `docs/architecture/deployment.md:462` | moved | `docs/specification/deployment/secrets.md` |
| `docs/architecture/configuration-reference.md:1-79` | moved | `docs/specification/deployment/configuration.md` |
| `docs/architecture/configuration-reference.md:80` | linked | site-crawl owns the job worker |
| `docs/architecture/configuration-reference.md:82-168` | moved | `docs/specification/deployment/configuration.md`. `RELEVANCE_SCORE_FLOOR=0.0` does not disable the filter |
| `docs/architecture/configuration-reference.md:170-176` | linked | page-fetch owns structured extraction |
| `docs/architecture/configuration-reference.md:178-222` | moved | `docs/specification/deployment/configuration.md`; url-safety owns the policy |
| `docs/architecture/configuration-reference.md:224` | linked | url-safety |
| `docs/architecture/configuration-reference.md:226-263` | moved | `docs/specification/deployment/configuration.md`, `docs/specification/deployment/secrets.md`. Every `THORONDOR_*` key except `THORONDOR_APP_NETWORK` is in `.env.example` too |
| `docs/architecture/configuration-reference.md:265-286` | moved | `docs/specification/deployment/configuration.md`, with the constraints the table left out |
| `docs/architecture/configuration-reference.md:288-290` | linked | url-safety owns the domain lists |
| `docs/architecture/configuration-reference.md:291-293` | moved | `docs/specification/deployment/model-servers.md`. Corrected: without `LLM_MODEL` the planner is not built, and Text Embeddings Inference rejects the request at `/rerank` |
| `docs/architecture/configuration-reference.md:295-307` | moved | `docs/specification/deployment/configuration.md` |
| `docs/architecture/configuration-reference.md:309-313` | linked | search owns the order of request, profile and default |
| `docs/architecture/configuration-reference.md:315-322` | linked | agent-interface owns the request limits |
| `docs/architecture/configuration-reference.md:324-330` | moved | `docs/specification/deployment/configuration.md` |
| `docs/architecture/dependencies.md:1-25` | dropped | The graph repeats the calls that search, page-fetch and chunking describe; `docs/specification/deployment/model-servers.md` has the calls to the model servers |
| `docs/architecture/dependencies.md:27-44` | moved | `docs/specification/deployment/upstream-components.md`, `docs/specification/deployment/images-and-releases.md`, `docs/specification/deployment/compose-stacks.md` |
| `docs/architecture/dependencies.md:82-97` | moved | `docs/specification/deployment/model-servers.md`, `docs/specification/deployment/upstream-components.md` |
| `docs/architecture/dependencies.md:106-108` | moved | `docs/specification/deployment/model-servers.md`; lines 99-105 and 109-110 belong to search, page-fetch and url-safety |
| `docs/architecture/dependencies.md:117-119` | moved | `docs/specification/deployment/deploy-scripts.md`; the other rows of the table belong to engineering |
| `docs/architecture/security.md:91-99` | moved | `docs/specification/deployment/secrets.md`. `docker compose restart` does not apply a new value; corrected |
| `docs/architecture/security.md:111` | moved | `docs/specification/deployment/compose-stacks.md` for the published port; agent-interface owns the binding |
| `docs/architecture/security.md:121` | moved | `docs/specification/deployment/secrets.md` |
| `docs/architecture/security.md:133` | moved | `docs/specification/deployment/secrets.md`. Corrected: a set `SEARXNG_API_KEY` does not protect the bundled SearXNG |
| `docs/architecture/overview.md:63-67` | moved | `docs/specification/deployment/upstream-components.md` and record 0806; url-safety owns the networks |
| `docs/architecture/overview.md:75-81` | moved | `docs/specification/deployment/model-servers.md` |
| `docs/architecture/overview.md:83-85` | linked | search and page-fetch own the use of the chat model; its endpoint is in `docs/specification/deployment/model-servers.md` |
| `docs/architecture/overview.md:140-156` | moved | `docs/specification/deployment/model-servers.md`, `docs/specification/deployment/compose-stacks.md`. Device names and hosts are dropped |
| `docs/architecture/overview.md:162-166` | moved | `docs/specification/deployment/model-servers.md` |
| `README.md:46-54` | moved | `docs/specification/deployment/compose-stacks.md`, `docs/specification/deployment/configuration.md`. Corrected: the base stack mounts the SearXNG folder read-write |
| `README.md:61-66` | moved | `docs/specification/deployment/upstream-components.md`, `docs/specification/deployment/deploy-scripts.md`, `docs/specification/deployment/model-servers.md`; the start route is in `README.md` |
| `README.md:122-126` | moved | `docs/specification/deployment/model-servers.md`; configurator owns the generated file |
| `README.md:128-157` | moved | `README.md` has the start route; `docs/specification/deployment/deploy-scripts.md` has the steps. Corrected: the script does not exit with an error on every failure |
| `README.md:159-167` | moved | `docs/specification/deployment/smoke-check.md`, `docs/specification/deployment/compose-stacks.md` |
| `README.md:169-194` | moved | `docs/specification/deployment/model-servers.md`. The step that gives the chunking service a route is added |
| `README.md:196-215` | moved | `docs/specification/deployment/production-slice.md`, `docs/specification/deployment/images-and-releases.md`. The named consumer is dropped |
| `README.md:217-240` | dropped | Integration recipe and tool registry of another product |
| `README.md:579-584` | linked | agent-interface owns `thorondor-mcp`; its variables are in `docs/specification/deployment/configuration.md` |
| `README.md:633-843` | moved | `docs/specification/deployment/configuration.md` |
| `README.md:844` | linked | url-safety |
| `README.md:846-871` | moved | `docs/specification/deployment/configuration.md`, `docs/specification/deployment/secrets.md`. Corrected: SearXNG does not accept `SEARXNG_API_KEY` |
| `README.md:884-886` | linked | engineering owns the analysis; the variables are in `docs/specification/deployment/configuration.md` |
| `README.md:888-894` | moved | `docs/specification/deployment/compose-stacks.md`; the renders are in `docs/agents/verify.md` |
| `README.md:900-914` | moved | `docs/specification/deployment/troubleshooting.md`. A changed port needs the deploy script or `up -d` |
| `README.md:916-917` | linked | agent-interface owns exposure |
| `README.md:919-929` | moved | `docs/specification/deployment/troubleshooting.md`, `docs/specification/deployment/secrets.md` |
| `AGENTS.md:69-70` | moved | `docs/specification/deployment/deploy-scripts.md`, `docs/specification/deployment/smoke-check.md`. The rule about the deploy and smoke commands |
| `AGENTS.md:71` | dropped | Integration recipe of another product |
| `AGENTS.md:72-75` | moved | `docs/specification/deployment/deploy-scripts.md`, `docs/specification/deployment/model-servers.md`. The rule about the llama.cpp files |
| `AGENTS.md:75-77` | moved | `docs/specification/deployment/images-and-releases.md` for the template copies; engineering owns the release guard and url-safety the network check |
| `AGENTS.md:79-82` | dropped | Integration recipe of another product |
| `AGENTS.md:109` | moved | `docs/adr/0806-crawl4ai-upstream-image.md`. The rule that Crawl4AI is an upstream image called over HTTP |
| `AGENTS.md:110` | moved | `docs/specification/deployment/model-servers.md` and record 0803. The rule that model endpoints are configured by the operator |
| `AGENTS.md:111-112` | moved | `docs/specification/deployment/configuration.md` and record 0802. The rule that every key is present and an optional one is blank |
| `AGENTS.md:121-124` | dropped | List of pages that this knowledge base replaces |
| `AGENTS.md:158-160` | moved | `docs/specification/deployment/configuration.md`. Corrected: Compose stops only for the keys it reads as `${NAME?}` |
| `AGENTS.md:160-162` | moved | `docs/adr/0806-crawl4ai-upstream-image.md`; search owns the rule about SearXNG and url-safety the proxy |
| `AGENTS.md:163-164` | moved | `docs/specification/deployment/model-servers.md` for the license check, `docs/specification/deployment/secrets.md` for the rule that secrets are never committed |
| `THIRD-PARTY-NOTICES.md:38-45` | moved | `docs/specification/deployment/production-slice.md` for the mirror; the license duties stay in `THIRD-PARTY-NOTICES.md` |
| `THIRD-PARTY-NOTICES.md:142-149` | moved | `docs/specification/deployment/upstream-components.md`; ticket 11 decides what the notices keep |
| `CONTRIBUTING.md:44-46` | moved | `docs/adr/0802-explicit-environment-keys.md`, `docs/adr/0806-crawl4ai-upstream-image.md`; the rule against vendored source is record 0901 of ticket 10 |

## Decision candidates

The candidates without a prefix are those of the deployment note.

| Choice | Record, or reason for none |
|---|---|
| SearXNG runs as an unmodified image referenced by digest | Digest: 0800. Unmodified image: none here, owned by ticket 02 |
| Crawl4AI is an upstream image consumed over HTTP and never vendored or built | 0806 |
| Crawl4AI owns its egress | None here, owned by ticket 06 |
| The first-party `ssrf-proxy` stays although Crawl4AI does not use it | None here, owned by ticket 06 |
| `/health` reports only the local process | None here, owned by ticket 07 |
| Compose uses no fallback values and every key is explicit | 0802. The chunking candidate "Every variable required, no code defaults" is the same choice |
| The orchestrator binds to `127.0.0.1` by default | None here, owned by ticket 07 |
| The chunker is internal-only, and a generated overlay adds egress | None here: the generated file is owned by ticket 08, the network by ticket 06 |
| The deploy and smoke scripts stay beside the configurator | 0805 |
| The CLI deploys published images from a managed project | None here, owned by ticket 08 |
| The production slice consumes images only | 0801 |
| Model servers are operator endpoints, with optional bundled profiles | 0803. The orchestrator candidate "Bring-your-own model endpoints" and the chunking candidate "Loads no model" state the same choice for the endpoints |
| A llama.cpp profile exists beside TEI | 0804 |
| Services install complete locks, base images are pinned by digest, and model revisions and hashes are pinned | Digests, revisions and hashes: 0800. Locks: record 0902 of ticket 10 |
| The chunker has a memory limit | 0807. The chunking candidate "768m container limit" is the same choice |
| The orchestrator and the chunker run with `init: true` | 0808 |
| Durable state is SQLite with one worker and one replica | None here, owned by ticket 04 |
| First-party containers run as a non-root user | 0809 |
| Sonar runs on a self-hosted runner, only for `dev` | None here, owned by ticket 10 |
| llama.cpp uses context and batch 8192 and `cls` pooling | 0810 |
| SearXNG note: the image is pinned by digest | 0800 |
| SearXNG note: the configuration mount is read-only in the production and CLI files | 0811 |
| SearXNG note: the health check calls `/healthz` and never `/search` | None here, owned by ticket 07 with `/health`; the probe is in `docs/specification/deployment/compose-stacks.md` |
| SearXNG note: the CLI copies managed assets once | None here, owned by ticket 08 |
| SearXNG note: every other candidate (engines, JSON format, limiter file, `X-Real-IP`, degraded reasons, egress, `SearchDiscovery`) | None here, owned by ticket 02, and by ticket 06 for the egress |
| CLI note: GGUF sources are pinned by revision and SHA-256 | 0800 for the pin; the download behavior is owned by ticket 08 |
| Crawl4AI runs with the upstream hardening (egress proxy note) | None here, owned by ticket 06; the limits are in `docs/specification/deployment/compose-stacks.md` |
