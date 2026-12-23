# URL safety
[System specification](../README.md)

Which addresses Thorondor may contact, how it identifies a URL, and which networks each container joins. Read this page before you change an address rule, a domain rule, a URL key, a Compose network or the egress proxy. Terms are in the [glossary](../../../GLOSSARY.md); the decisions that govern this capability are listed under `Architectural decisions`.

## What it owns

- The address policy and the domain lists that decide whether a URL is sent to the crawler, and the check of the final URL.
- The roles of a URL and the deduplication key.
- The networks of every Compose file, the isolation of the crawler and the script that checks it.
- The egress proxy in `ssrf-proxy/`.

## How it behaves

- The orchestrator accepts an `http` or `https` URL when none of the addresses of its host is in a configured category or on the configured list of blocked addresses ([Address policy](address-policy.md)). Host resolution runs on a dedicated worker pool bounded by `DNS_LOOKUP_TIMEOUT_S` and fails closed on timeout or saturation.
- The operator can block hosts or permit only a list of hosts, and a search request can narrow that choice further ([Domain lists](domain-lists.md)).
- When Crawl4AI reports a final URL that differs from the requested one, the orchestrator applies the same rules to it before it accepts the page as content ([Final-URL check](final-url-check.md)).
- The same rules apply to the [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses) at which some pages are read. When they refuse it, the normal page is read.
- A URL keeps separate values for what was requested, what was reached and what counts as the same page ([URL identity](url-identity.md)).
- Crawl4AI shares one internal network with the orchestrator and has a second network of its own for target sites ([Networks](networks.md)). The release guard checks that isolation in the rendered Compose files ([Compose egress check](compose-egress-check.md)).
- The egress proxy runs in every stack, and no service is configured to use it ([Egress proxy](egress-proxy.md)).

## Where to change it

| Change | Start in |
|---|---|
| An address rule, or the way a host is resolved | `orchestrator/url_safety.py`, and the copy of the rule in `ssrf-proxy/proxy.py` |
| Where the check runs before a fetch | `build_deps_from_settings` in `orchestrator/pipeline_seams.py`, `orchestrator/fetch_pipeline.py`, `orchestrator/site_pipeline.py` |
| A domain rule | `domain_lists` in `orchestrator/selection.py`, and `_operator_domain_allows` in `orchestrator/pipeline_seams.py` |
| The final-URL check | `_has_unsafe_final_url` in `orchestrator/clients/crawl4ai_client.py` |
| A URL key | `orchestrator/url_identity.py` |
| A network or a network member | `docker-compose.yml`, `thorondor_cli/assets/docker-compose.yml` and `docker-compose.production.yml` together |
| A rule of the Compose egress check | `scripts/check_compose_egress.py` |
| The egress proxy | `ssrf-proxy/proxy.py` |
| A default or the validation of a variable | [Deployment](../deployment/README.md) |

## Source and verification

| Behavior | Implementation | Tests |
|---|---|---|
| [Address policy](address-policy.md) | `orchestrator/url_safety.py` | `orchestrator/tests/test_url_safety_async.py`, `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_fetch_pipeline.py`, `orchestrator/tests/test_site_pipeline.py` |
| [Domain lists](domain-lists.md) | `orchestrator/pipeline_seams.py`, `orchestrator/selection.py` | `orchestrator/tests/test_pipeline.py`, `orchestrator/tests/test_selection.py`, `orchestrator/tests/test_settings.py` |
| [Final-URL check](final-url-check.md) | `orchestrator/clients/crawl4ai_client.py`, `orchestrator/site_pipeline.py`, `orchestrator/fetch_pipeline.py` | `orchestrator/tests/test_crawl4ai_client.py`, `orchestrator/tests/test_site_pipeline.py` |
| [URL identity](url-identity.md) | `orchestrator/url_identity.py` | `orchestrator/tests/test_url_identity.py`, `orchestrator/tests/test_crawl_policy.py` |
| [Networks](networks.md) | `docker-compose.yml`, `thorondor_cli/assets/docker-compose.yml`, `docker-compose.production.yml` | The release guard, and the Compose renders of the [Gate 1 commands](../../agents/verify.md#gate-1-deterministic-checks-reference) |
| [Compose egress check](compose-egress-check.md) | `scripts/check_compose_egress.py` | `orchestrator/tests/test_compose_egress.py` |
| [Egress proxy](egress-proxy.md) | `ssrf-proxy/proxy.py` | `orchestrator/tests/test_ssrf_proxy.py` |

## Outcomes to preserve

| Outcome | How to check it | Proving test |
|---|---|---|
| A discovered URL whose host is, or resolves to, an address the policy blocks is not selected and not sent to the crawler | Run the test | `test_unsafe_seed_urls_drop_before_selection_and_extraction` in `orchestrator/tests/test_pipeline.py` |
| A numeric spelling of a loopback address is treated as that address | Run the test | `test_encoded_loopback_hosts_drop_before_extraction` in `orchestrator/tests/test_pipeline.py` |
| A URL with a scheme other than `http` or `https`, or with none, is not sent to the crawler | Run the test | `test_unsafe_schemes_and_schemeless_candidates_drop_before_extraction` in `orchestrator/tests/test_pipeline.py` |
| A resolver error refuses the URL | Run the test | `test_async_url_safety_exceptions_fail_closed` in `orchestrator/tests/test_url_safety_async.py` |
| A stalled DNS lookup times out and fails closed without starving unrelated workers | Run the tests | `test_async_dns_timeout_fails_closed_without_blocking_event_loop` and `test_saturated_dns_pool_fails_closed_and_keeps_default_executor_responsive` in `orchestrator/tests/test_url_safety_async.py` |
| A slow DNS answer does not delay `/health` | Run the test | `test_health_stays_responsive_while_url_safety_dns_is_slow` in `orchestrator/tests/test_app_rest.py` |
| A fetch of a blocked target answers `unsafe_target` without a crawler request | `POST /v1/fetch` with `http://127.0.0.1/` against a running stack | `test_fetch_rejects_unsafe_targets_without_dispatch` in `orchestrator/tests/test_fetch_pipeline.py` |
| A map or crawl of a blocked seed answers `unsafe_seed` without a crawler request | `POST /v1/map` with `http://127.0.0.1/` against a running stack | `test_unsafe_seed_fails_without_target_dispatch` in `orchestrator/tests/test_site_pipeline.py` |
| A caller cannot widen the operator's domain allowlist | Search with `domains` outside `DOMAIN_ALLOWLIST` while `ALLOWLIST_ONLY=true`; the reason is `no_urls_after_selection` | `test_operator_allowlist_only_intersects_request_domains` in `orchestrator/tests/test_pipeline.py` |
| The operator's lists also apply to fetch, map and crawl targets | Run the test | `test_operator_domain_policy_applies_to_direct_crawl_targets` in `orchestrator/tests/test_pipeline.py` |
| A machine-readable address that the operator's lists or the address rule refuse is not requested | Run the tests | `test_domain_lists_of_the_operator_decide_whether_a_site_api_is_read` and `test_site_api_at_a_private_address_is_not_read` in `orchestrator/tests/test_settings.py` |
| A page whose final URL fails the check is not accepted as content | Run the test | `test_unsafe_redirect_takes_precedence_over_page_classification` in `orchestrator/tests/test_crawl4ai_client.py` |
| Only the orchestrator shares the crawler's control network | `bash scripts/check-release-guard.sh` | `test_requires_isolated_internal_control_network` in `orchestrator/tests/test_compose_egress.py` |
| No other service joins the crawler's egress network | `bash scripts/check-release-guard.sh` | `test_requires_dedicated_egress_network` in `orchestrator/tests/test_compose_egress.py` |
| The crawler's egress network has the highest gateway priority | `bash scripts/check-release-guard.sh` | `test_requires_egress_as_default_gateway` in `orchestrator/tests/test_compose_egress.py` |
| `www` and apex hosts have different deduplication keys | Run the test | `test_www_and_apex_hosts_have_distinct_dedup_keys` in `orchestrator/tests/test_url_identity.py` |
| The egress proxy refuses a host when one of its DNS answers is blocked | Run the test | `test_proxy_rejects_any_unsafe_dns_answer` in `orchestrator/tests/test_ssrf_proxy.py` |

## Surface

The REST routes and MCP tools whose URLs this capability checks are listed in the [Agent interface](../agent-interface/README.md). The capability has these entry points of its own:

| Entry point | Authorization | Side effects | Response |
|---|---|---|---|
| `python scripts/check_compose_egress.py`, with a rendered Compose configuration on standard input | Local command | None | Exit code `0`, or `1` with one error per line on standard error |
| Egress proxy, `CONNECT <host>:<port>` on `PROXY_PORT` | None; no Compose file publishes the port | A DNS lookup and a TCP connection to the target; a warning in the log when the target is refused | `200 Connection Established`, `400`, `403`, or a closed connection |
| Egress proxy, a plain HTTP request on `PROXY_PORT` | None; no Compose file publishes the port | A DNS lookup and a TCP connection to the target; a warning in the log when the target is refused | The response of the target, `400`, `403`, or a closed connection |

## Architectural decisions

- [Check target addresses in the orchestrator as well as in Crawl4AI](../../adr/0500-check-addresses-in-the-orchestrator-and-in-crawl4ai.md)
- [Decide by resolved address and refuse a host when any address is blocked](../../adr/0501-decide-by-resolved-address.md)
- [Read the blocked categories and addresses from the environment](../../adr/0502-read-the-address-policy-from-the-environment.md)
- [Accept only `http` and `https` URLs](../../adr/0503-accept-only-http-and-https-urls.md)
- [Resolve hosts in worker threads](../../adr/0504-resolve-hosts-in-worker-threads.md)
- [Match a domain entry with the host and its subdomains](../../adr/0505-match-domain-entries-with-subdomains.md)
- [Intersect the caller's domains with the operator's allowlist](../../adr/0506-intersect-caller-domains-with-the-operator-allowlist.md)
- [Check the final URL after the fetch instead of probing redirects first](../../adr/0507-check-the-final-url-after-the-fetch.md)
- [Keep the roles of a URL separate](../../adr/0508-keep-the-roles-of-a-url-separate.md)
- [Remove only `utm_` parameters from the deduplication key](../../adr/0509-remove-only-utm-parameters-from-the-deduplication-key.md)
- [Treat a declared canonical URL as information only](../../adr/0510-treat-a-declared-canonical-url-as-information-only.md)
- [Encode hosts in the deduplication key with IDNA 2008](../../adr/0511-encode-hosts-in-the-deduplication-key-with-idna-2008.md)
- [Let Crawl4AI's own proxy make the target connections](../../adr/0512-let-crawl4ai-make-the-target-connections.md)
- [Give the crawler a control network and an egress network of its own](../../adr/0513-give-the-crawler-two-networks-of-its-own.md)
- [Set the gateway priority on the crawler's egress network](../../adr/0514-set-the-gateway-priority-on-the-crawler-egress-network.md)
- [Separate provider egress from crawler egress](../../adr/0515-separate-provider-egress-from-crawler-egress.md)
- [Attach the orchestrator to the egress network](../../adr/0516-attach-the-orchestrator-to-the-egress-network.md)
- [Keep the egress proxy in every stack](../../adr/0517-keep-the-egress-proxy-in-every-stack.md)
- [Run Crawl4AI with the upstream hardening and probe its `/health`](../../adr/0518-run-crawl4ai-with-the-upstream-hardening.md)
- [DNS lookups have an explicit timeout on a dedicated worker pool](../../adr/0519-dns-lookups-have-an-explicit-timeout.md)

## Topics

- [Address policy](address-policy.md): the scheme rule, the address rule and the callers that apply them.
- [Domain lists](domain-lists.md): the hosts that the operator and the caller permit or block.
- [Final-URL check](final-url-check.md): the check of the URL that Crawl4AI reports after a fetch.
- [URL identity](url-identity.md): the roles of a URL, the deduplication key and the capability that uses each key.
- [Networks](networks.md): the networks of every Compose file and the isolation of the crawler.
- [Compose egress check](compose-egress-check.md): the rules that the release guard applies to the crawler's networks and container.
- [Egress proxy](egress-proxy.md): what the proxy in `ssrf-proxy/` does and where it runs.
