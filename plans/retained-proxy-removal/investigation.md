# Removal of the egress proxy

## Summary

Every Thorondor stack starts a small extra program, the egress proxy. It once carried the traffic of the page reader to the web. The page reader now has its own route, and nothing is set up to use the extra program any more. It was kept because an existing installation might still have depended on it.

The installation that was known to depend on it no longer does. So the question is whether to remove the program: its source, its container in every stack, its published image and its eleven settings.

Removing it gives every operator one container less to run and update, and gives the project one image less to publish and one copy less of the address rules to keep equal. The cost is one change for people who update: an installation that uses the proxy for something of its own loses it.

This file collects the facts and the open decisions. Nothing is decided. The next step is `/investigate` with this file, or a decision to keep the proxy.

## Exploration & Evidence

### What it does today

- `ssrf-proxy/proxy.py` is a forward proxy for `CONNECT` and plain HTTP. [Egress proxy](../../docs/specification/url-safety/egress-proxy.md) describes its behavior.
- It runs as `egress-proxy` in `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml`, and as `thorondor-egress-proxy` in `docker-compose.production.yml`.
- Record [0517](../../docs/adr/0517-keep-the-egress-proxy-in-every-stack.md) keeps it because existing deployments may depend on it. Record [0512](../../docs/adr/0512-let-crawl4ai-make-the-target-connections.md) has the reason why Crawl4AI does not use it.

### Nothing uses it

| Question | Evidence |
|---|---|
| Does a service send its traffic there? | No Compose file sets `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` or a URL with the service name, and no service has a `depends_on` on it |
| May Crawl4AI use it? | `scripts/check_compose_egress.py` fails when `crawl4ai` has a proxy variable, and the release guard runs that check |
| Does Python code of another component import it? | Only `orchestrator/tests/test_ssrf_proxy.py` loads `ssrf-proxy/proxy.py` |
| Is the port published on the host? | No Compose file publishes it |
| Is the consumer that the removal waited for still there? | No. The plan of commit `79582e2` kept the proxy until every deployment consumer was confirmed absent, and the known consumer has removed its Thorondor integration |

### What a removal touches

| Area | Locations |
|---|---|
| Source and image | `ssrf-proxy/proxy.py`, `ssrf-proxy/Dockerfile` |
| Services | `egress-proxy` in `docker-compose.yml` and `thorondor_cli/assets/docker-compose.yml`, `thorondor-egress-proxy` in `docker-compose.production.yml`. The networks stay: SearXNG uses them in every file |
| Settings | The eleven `PROXY_*` keys in `.env.example` and `thorondor_cli/templates/env.example`; `THORONDOR_EGRESS_PROXY_IMAGE` in these two files, `.env.production.example` and `thorondor_cli/templates/env.production.example` |
| Configurator | The four numeric `PROXY_*` keys in the type checks of `thorondor_cli/state.py:39-42` |
| Tests | `orchestrator/tests/test_ssrf_proxy.py`. `orchestrator/tests/test_compose_egress.py:112` uses the service name only as a sample address |
| Release guards | `scripts/check-release-guard.sh:50`, `scripts/check-release-guard.sh:69`, `scripts/check-release-guard.ps1:76`, `scripts/check-release-guard.ps1:93` |
| Workflows and analysis | The image entry in `.github/workflows/publish-images.yml:76-78`, the compile step in that file and in `.github/workflows/release-guard.yml:44`, `scripts/sonar.ps1:76`, `sonar-project.properties:7` and the source list of `.github/workflows/sonar.yml:50` |
| Published image | `ghcr.io/feanorscodesl/thorondor-egress-proxy`: its existing tags, and the next releases without it |
| Documentation | `docs/specification/url-safety/egress-proxy.md` and its links; the service, network, image and variable tables of URL safety, Deployment and the configurator; the rows in `docs/specification/implementation.md` and `docs/REPO_NAVIGATION_MAP.md`; the glossary term; `source_areas` in `docs/knowledge-base.json`; record `0517`, which a new record replaces, and the records `0501`, `0502`, `0512`, `0801`, `0802` and `0809` where they name the proxy |

`CRAWL4AI_*`, `URL_SAFETY_*`, `orchestrator/url_safety.py` and the egress check stay as they are: they do not depend on the proxy.

### Open findings that a removal closes

The rows `url-safety-1`, `url-safety-2`, `url-safety-3`, `url-safety-4` and `url-safety-7` of the [findings](../documentation-findings/investigation.md#url-safety).

## Open decisions

1. **Remove or keep.** Removing it is the purpose of this effort. Keeping it needs a reason that is true today, and record `0517` then states that reason.
2. **One step or two.** Remove the service, the keys and the source in one release. Or first take the service out of the Compose files, and delete the source, the image entry and the keys in the next release, so that an operator who uses the image alone gets a warning.
3. **Old keys.** An existing `.env` keeps its `PROXY_*` keys. Leave them there without effect, or let the configurator remove them on a save.
4. **The old container.** Compose does not remove the container of a service that is gone from the file unless it is told to. Decide whether the deploy scripts and the dashboard pass `--remove-orphans`, or whether the upgrade notes ask for it. Check the effect first on a project that shares the name `thorondor`.
5. **The published image.** Leave the existing tags in the registry, or delete them. Deleting breaks an installation that pins them.

## Verification to plan

- The three Compose files render, and the release guards and the three test suites pass.
- The [full stack check](../../docs/agents/verify.md#full-stack) passes: a search returns passages, so SearXNG, Crawl4AI and the model servers work without the proxy.
- `git grep -i -e ssrf-proxy -e egress-proxy -e PROXY_` finds nothing outside `docs/adr/`, the egress check and its test.
