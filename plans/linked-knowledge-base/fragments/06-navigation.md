# Navigation rows of URL safety

## docs/README.md

| If you need to… | Start here |
|---|---|
| Know why a URL is refused, or change that rule | [Address policy](specification/url-safety/address-policy.md) and [Domain lists](specification/url-safety/domain-lists.md) |
| Know which networks a container joins and which port is published | [Networks](specification/url-safety/networks.md) |

## docs/REPO_NAVIGATION_MAP.md

These rows replace the row "Change an address rule, a URL key or the crawler's networks".

| Task | Guide | Source | Tests |
|---|---|---|---|
| Change which addresses are refused | [Address policy](specification/url-safety/address-policy.md) | `orchestrator/url_safety.py`, `ssrf-proxy/proxy.py` | `orchestrator/tests/test_url_safety_async.py`, `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_ssrf_proxy.py` |
| Change a domain allowlist or blocklist rule | [Domain lists](specification/url-safety/domain-lists.md) | `orchestrator/pipeline.py`, `orchestrator/selection.py` | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_selection.py` |
| Change what happens after a redirect | [Final-URL check](specification/url-safety/final-url-check.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/site_pipeline.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_site_pipeline.py`, `orchestrator/tests/test_page_cache.py` |
| Change how two URLs are compared | [URL identity](specification/url-safety/url-identity.md) | `orchestrator/url_identity.py` | `orchestrator/tests/test_url_identity.py`, `orchestrator/tests/test_crawl_policy.py` |
| Change a network, or the container of the crawler | [Networks](specification/url-safety/networks.md), [Compose egress check](specification/url-safety/compose-egress-check.md) | `docker-compose.yml`, `docker-compose.production.yml`, `thorondor_cli/assets/docker-compose.yml`, `scripts/check_compose_egress.py` | `orchestrator/tests/test_compose_egress.py`, the release guard |
| Change the egress proxy | [Egress proxy](specification/url-safety/egress-proxy.md) | `ssrf-proxy/proxy.py`, `ssrf-proxy/Dockerfile` | `orchestrator/tests/test_ssrf_proxy.py` |

## docs/specification/README.md

The row of the capability list needs no change. Step 3 of "An agent searches the live web", step 2 of "An agent reads pages it knows" and step 3 of "An agent maps or crawls one site" can link `[Address policy](url-safety/address-policy.md)` instead of the capability page.

## docs/specification/implementation.md

No change: the four rows of `orchestrator/url_safety.py`, `orchestrator/url_identity.py`, `ssrf-proxy` and `scripts/check_compose_egress.py` exist.

## docs/specification/references.md

| Question | Material |
|---|---|
| Which checks decide whether a URL is requested, and where do they run? | [Address policy](url-safety/address-policy.md) |
| Which services can reach the crawler, and how does it reach target sites? | [Networks](url-safety/networks.md) |

## docs/adr/README.md

Group `## URL safety`:

- [Check target addresses in the orchestrator as well as in Crawl4AI](0500-check-addresses-in-the-orchestrator-and-in-crawl4ai.md)
- [Decide by resolved address and refuse a host when any address is blocked](0501-decide-by-resolved-address.md)
- [Read the blocked categories and addresses from the environment](0502-read-the-address-policy-from-the-environment.md)
- [Accept only `http` and `https` URLs](0503-accept-only-http-and-https-urls.md)
- [Resolve hosts in worker threads](0504-resolve-hosts-in-worker-threads.md)
- [Match a domain entry with the host and its subdomains](0505-match-domain-entries-with-subdomains.md)
- [Intersect the caller's domains with the operator's allowlist](0506-intersect-caller-domains-with-the-operator-allowlist.md)
- [Check the final URL after the fetch instead of probing redirects first](0507-check-the-final-url-after-the-fetch.md)
- [Keep the roles of a URL separate](0508-keep-the-roles-of-a-url-separate.md)
- [Remove only `utm_` parameters from the deduplication key](0509-remove-only-utm-parameters-from-the-deduplication-key.md)
- [Treat a declared canonical URL as information only](0510-treat-a-declared-canonical-url-as-information-only.md)
- [Encode hosts in the deduplication key with IDNA 2008](0511-encode-hosts-in-the-deduplication-key-with-idna-2008.md)
- [Let Crawl4AI's own proxy make the target connections](0512-let-crawl4ai-make-the-target-connections.md)
- [Give the crawler a control network and an egress network of its own](0513-give-the-crawler-two-networks-of-its-own.md)
- [Set the gateway priority on the crawler's egress network](0514-set-the-gateway-priority-on-the-crawler-egress-network.md)
- [Separate provider egress from crawler egress](0515-separate-provider-egress-from-crawler-egress.md)
- [Attach the orchestrator to the egress network](0516-attach-the-orchestrator-to-the-egress-network.md)
- [Keep the egress proxy in every stack](0517-keep-the-egress-proxy-in-every-stack.md)
- [Run Crawl4AI with the upstream hardening and probe its `/health`](0518-run-crawl4ai-with-the-upstream-hardening.md)

## docs/specification/stories.md

No row: this capability has no product contract.
