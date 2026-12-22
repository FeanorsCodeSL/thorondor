# Coverage of URL safety

Lines are those of `c831736`. "Corrected" means that the target page states what the code does where the passage did not. A passage that several capabilities share is listed with the part that this ticket took.

## Legacy passages

| Legacy passage | Treatment | Target page or reason |
|---|---|---|
| `docs/architecture/security.md:1-9` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md) and [Final-URL check](../../../docs/specification/url-safety/final-url-check.md); the threat table as a form is dropped |
| `docs/architecture/security.md:15-30` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md), corrected: a refusal is a typed outcome in fetch, map and crawl; an embedded IPv4 address is checked as well as the IPv6 address |
| `docs/architecture/security.md:32` | moved | [Final-URL check](../../../docs/specification/url-safety/final-url-check.md), corrected to what the check decides; the redirect-hop setting of Crawl4AI is dropped as a fact of the upstream image |
| `docs/architecture/security.md:34-44` | linked | [Deployment](../../../docs/specification/deployment/README.md): the behavior of Crawl4AI's own proxy belongs to `upstream-components.md` |
| `docs/architecture/security.md:46` | moved | [Networks](../../../docs/specification/url-safety/networks.md) |
| `docs/architecture/security.md:48` | moved | [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md), corrected: the service is `egress-proxy`; the wording about a temporary state is dropped |
| `docs/architecture/security.md:50-60` | moved | The meaning of each value in [Address policy](../../../docs/specification/url-safety/address-policy.md); defaults linked to [Deployment](../../../docs/specification/deployment/README.md) |
| `docs/architecture/security.md:62` | moved | [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md) |
| `docs/architecture/security.md:64-74` | moved | [Domain lists](../../../docs/specification/url-safety/domain-lists.md), corrected: the operator's lists apply to fetch, map, crawl and final URLs, and `domains` cannot replace an empty operator list |
| `docs/architecture/security.md:101-111` | moved | [Networks](../../../docs/specification/url-safety/networks.md) and [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md), corrected: members of `egress`, the production slice, and the full rule list |
| `docs/architecture/security.md:113-115` | dropped | A heading and a summary of other pages |
| `docs/architecture/security.md:122` | moved | [Domain lists](../../../docs/specification/url-safety/domain-lists.md), under Limits |
| `docs/architecture/security.md:134` | moved | [Networks](../../../docs/specification/url-safety/networks.md) and [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md) |
| `docs/architecture/overview.md:65` | moved | The control network in [Networks](../../../docs/specification/url-safety/networks.md); the use of the API belongs to page fetch and the image to deployment |
| `docs/architecture/overview.md:67` | moved | [Networks](../../../docs/specification/url-safety/networks.md), corrected: the network is dedicated, not outbound-only; the proxy inside Crawl4AI is linked to deployment |
| `docs/architecture/overview.md:69-71` | moved | [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md), corrected: it also forwards plain HTTP; the planned work is dropped |
| `docs/architecture/overview.md:73` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md) and record `0500` |
| `docs/architecture/overview.md:114` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md) |
| `docs/architecture/overview.md:118` | moved | The network and final-URL sentences in [Networks](../../../docs/specification/url-safety/networks.md) and [Final-URL check](../../../docs/specification/url-safety/final-url-check.md); the rest belongs to page fetch |
| `docs/architecture/overview.md:136` | moved | The safety check of each candidate in [Address policy](../../../docs/specification/url-safety/address-policy.md); the rest belongs to site crawl |
| `docs/architecture/overview.md:168` | moved | [Domain lists](../../../docs/specification/url-safety/domain-lists.md) |
| `docs/architecture/overview.md:179` | moved | The container posture in [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md); the rest belongs to the agent interface |
| `docs/architecture/pipeline-workflow.md:31` | moved | The order of the safety filter and the domain lists in [Domain lists](../../../docs/specification/url-safety/domain-lists.md); the diagram belongs to search |
| `docs/architecture/pipeline-workflow.md:35-36` | linked | [Deployment](../../../docs/specification/deployment/README.md): behavior of the upstream image |
| `docs/architecture/pipeline-workflow.md:62` | moved | The safety check before the cache in [Address policy](../../../docs/specification/url-safety/address-policy.md); the rest belongs to page fetch |
| `docs/architecture/pipeline-workflow.md:74-76` | moved | The check of the seed and of each candidate in [Address policy](../../../docs/specification/url-safety/address-policy.md); the rest belongs to site crawl |
| `docs/architecture/pipeline-workflow.md:103-106` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md) and [Domain lists](../../../docs/specification/url-safety/domain-lists.md); the diagram belongs to search |
| `docs/architecture/url-identity-and-outcomes.md:1-32` | moved | [URL identity](../../../docs/specification/url-safety/url-identity.md), corrected: only tests build `UrlIdentity` and `CacheIdentity`, and search and the page cache use keys of their own; line 32 on the cache key belongs to page fetch |
| `docs/architecture/url-identity-and-outcomes.md:77` | dropped | A heading |
| `docs/architecture/url-identity-and-outcomes.md:81` | moved | [Networks](../../../docs/specification/url-safety/networks.md) and [Final-URL check](../../../docs/specification/url-safety/final-url-check.md) |
| `docs/architecture/configuration-reference.md:24` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the variable |
| `docs/architecture/configuration-reference.md:178-186` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the defaults; the meaning is in [Address policy](../../../docs/specification/url-safety/address-policy.md) |
| `docs/architecture/configuration-reference.md:195-201` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the defaults; the behavior is in [Domain lists](../../../docs/specification/url-safety/domain-lists.md) |
| `docs/architecture/configuration-reference.md:203-216` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the defaults; the behavior is in [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md) |
| `docs/architecture/configuration-reference.md:218-224` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the variable; its place in the isolation of the crawler is in [Networks](../../../docs/specification/url-safety/networks.md) |
| `docs/architecture/configuration-reference.md:284-285` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns validation; the category names are in [Address policy](../../../docs/specification/url-safety/address-policy.md) |
| `docs/architecture/configuration-reference.md:290` | moved | [Domain lists](../../../docs/specification/url-safety/domain-lists.md), corrected: `domains` does not rescue an empty operator list |
| `docs/architecture/dependencies.md:17` | linked | [Networks](../../../docs/specification/url-safety/networks.md) for the route, [Deployment](../../../docs/specification/deployment/README.md) for the upstream proxy |
| `docs/architecture/dependencies.md:33` | moved | The purpose of the proxy in [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md); the image belongs to deployment |
| `docs/architecture/dependencies.md:110` | moved | [Networks](../../../docs/specification/url-safety/networks.md) |
| `docs/architecture/deployment.md:17` | moved | [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md) |
| `docs/architecture/deployment.md:78-85` | moved | [Networks](../../../docs/specification/url-safety/networks.md) and [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md); the Docker versions belong to deployment |
| `docs/architecture/deployment.md:159` | linked | [Networks](../../../docs/specification/url-safety/networks.md) for the setting, [Deployment](../../../docs/specification/deployment/README.md) for what the image does with it |
| `docs/architecture/deployment.md:178-179` | moved | [Networks](../../../docs/specification/url-safety/networks.md), corrected: the network comes from the Compose file, not from the environment file |
| `docs/architecture/deployment.md:254-267` | moved | The network that the overlay adds in [Networks](../../../docs/specification/url-safety/networks.md); when it is written belongs to the configurator |
| `docs/architecture/deployment.md:455` | moved | [Domain lists](../../../docs/specification/url-safety/domain-lists.md), under Limits |
| `docs/architecture/deployment.md:456` | moved | [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md) |
| `README.md:24-25` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md) and [Domain lists](../../../docs/specification/url-safety/domain-lists.md) |
| `README.md:36` | moved | [Networks](../../../docs/specification/url-safety/networks.md), corrected: production model traffic uses the external network |
| `README.md:45` | moved | [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md), corrected: it also forwards plain HTTP |
| `README.md:49` | moved | The proxy service in [Networks](../../../docs/specification/url-safety/networks.md); the stack belongs to deployment |
| `README.md:122-126` | moved | The network that the overlay adds in [Networks](../../../docs/specification/url-safety/networks.md); the rest belongs to the configurator |
| `README.md:299-300` | linked | [Domain lists](../../../docs/specification/url-safety/domain-lists.md) for the behavior; the fields belong to the agent interface |
| `README.md:654` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the variable |
| `README.md:798-806` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the defaults; the meaning is in [Address policy](../../../docs/specification/url-safety/address-policy.md) |
| `README.md:815-821` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the defaults; the behavior is in [Domain lists](../../../docs/specification/url-safety/domain-lists.md), corrected |
| `README.md:823-836` | linked | [Deployment](../../../docs/specification/deployment/README.md) owns the defaults; the behavior is in [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md) |
| `README.md:838-844` | moved | [Networks](../../../docs/specification/url-safety/networks.md); the behavior of the upstream proxy is linked to deployment |
| `README.md:923` | moved | The control network in [Networks](../../../docs/specification/url-safety/networks.md); the credential belongs to deployment |
| `README.md:926` | moved | The crawler's route in [Networks](../../../docs/specification/url-safety/networks.md); the troubleshooting text belongs to deployment |
| `AGENTS.md:47-52` | moved | The two crawler networks in [Networks](../../../docs/specification/url-safety/networks.md), the proxy outside the target-site path in [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md), and the two checks of the orchestrator in [Address policy](../../../docs/specification/url-safety/address-policy.md) and [Final-URL check](../../../docs/specification/url-safety/final-url-check.md) |
| `AGENTS.md:66` | moved | The egress part of the guard in [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md); the command belongs to engineering |
| `AGENTS.md:75-77` | moved | [Compose egress check](../../../docs/specification/url-safety/compose-egress-check.md), corrected: the guard does not compare the base file with the CLI file |
| `AGENTS.md:125-126` | dropped | A list of the replaced pages |
| `AGENTS.md:135-137` | moved | The rule to preserve URL safety is `Outcomes to preserve` in [URL safety](../../../docs/specification/url-safety/README.md); the other rules belong to their capabilities |
| `AGENTS.md:161-163` | moved | [Networks](../../../docs/specification/url-safety/networks.md) and [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md) |
| `CONTRIBUTING.md:4-5` | moved | [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md); ticket 11 rewrites the page |
| `SECURITY.md:25` | moved | [Address policy](../../../docs/specification/url-safety/address-policy.md), [Networks](../../../docs/specification/url-safety/networks.md) and [Egress proxy](../../../docs/specification/url-safety/egress-proxy.md); ticket 11 rewrites the page |

## Decision candidates of `research/ssrf-proxy.md`

| Candidate | Record, or the reason for none |
|---|---|
| Crawl4AI's own DNS-pinning proxy replaces the first-party one | `0512` |
| The first-party proxy is retained | `0517` |
| `crawl-control` and `crawl-egress` are separate networks | `0513` |
| `crawl-egress` has gateway priority 1 | `0514` |
| `CRAWL4AI_ALLOW_INTERNAL_URLS` is false and no external proxy variables are set | `0512`, the same choice |
| Provider egress is separate from crawl egress | `0515`; the attachment of the orchestrator is `0516`, reason not recorded |
| There is no direct static HTTP fetch route | None here: page fetch owns `orchestrator/clients/crawl4ai_client.py` |
| Crawl4AI runs with the upstream hardening, and its healthcheck probes `/health` | `0518`; deployment owns the image pin |
| SSRF protection has two layers | `0500` |
| The filters reject a host when any DNS answer is unsafe, and use configurable categories plus special IPs | `0501` for the rule; `0502` for the configuration, reason not recorded |

## Decision candidates of `research/orchestrator.md`

| Candidate | Record, or the reason for none |
|---|---|
| Separate URL roles; `www` and apex stay distinct | `0508` |
| A declared canonical URL is untrusted and never followed | `0510` |
| Crawl4AI is the only target-site route; direct static HTTP rejected | None here: page fetch owns the client |
| Crawl4AI's own pinning proxy replaces the first-party proxy; that proxy stays packaged | `0512` and `0517` |
| `document_id` hashes the final URL and the full cleaned Markdown | None here: search owns evidence identity |

## Decisions found in the deleted documents and the replaced pages

| Decision | Record |
|---|---|
| Only `http` and `https` URLs are accepted | `0503` |
| DNS lookups run in worker threads | `0504` |
| Domain entries match canonical hosts and subdomains | `0505` |
| The operator's allowlist binds every caller | `0506` |
| The final URL is checked after the fetch, and the `HEAD` preflight was removed | `0507` |
| The deduplication key removes only `utm_` parameters | `0509` |
| The deduplication key encodes hosts with IDNA 2008 | `0511` |
