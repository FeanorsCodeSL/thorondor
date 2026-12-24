# Address policy
[URL safety](README.md) · [System specification](../README.md)

Which URLs the orchestrator sends to the crawler. This page owns the scheme rule, the address rule and the list of callers that apply them. Read it before you change `orchestrator/url_safety.py`.

`is_safe_crawl_url(url, policy)` decides synchronously for one URL, and `is_safe_crawl_url_async(url, policy)` runs the bounded asynchronous check. `UrlSafetyPolicy` holds the configured rule and `dns_lookup_timeout_s`, and `load_settings` in `orchestrator/settings.py` builds it from the `URL_SAFETY_*` variables and `DNS_LOOKUP_TIMEOUT_S`, whose defaults and validation [Deployment](../deployment/README.md) owns.

## Flow

1. The scheme must be `http` or `https`, and the URL must have a host.
2. A host that is an IP literal is checked without a DNS lookup. The numeric spellings of IPv4 that `parse_ip_literal` reads, such as `2130706433`, `0x7f000001`, `0177.0.0.1` and `127.1`, are literals too.
3. Any other host is resolved with `socket.getaddrinfo`, for IPv4 and IPv6. In `is_safe_crawl_url_async`, the lookup runs on a dedicated `ThreadPoolExecutor` (`url-safety-dns`) of `MAX_URL_SAFETY_CONCURRENCY` (20) workers under a single `DNS_LOOKUP_TIMEOUT_S` deadline covering both permit acquisition and resolution.
4. Every address must pass the address rule. One blocked address refuses the host.
5. A URL that cannot be parsed, a host without addresses, a resolver error, a timeout past `DNS_LOOKUP_TIMEOUT_S`, or pool saturation is refused (`False`).

## Address rule

An address is blocked when it equals an entry of `URL_SAFETY_BLOCKED_SPECIAL_IPS`, or when it is in a category that `URL_SAFETY_BLOCKED_IP_CATEGORIES` names. A category is one attribute of Python's `ipaddress` address objects:

| Category | Attribute |
|---|---|
| `loopback` | `is_loopback` |
| `link_local` | `is_link_local` |
| `private` | `is_private` |
| `reserved` | `is_reserved` |
| `multicast` | `is_multicast` |
| `unspecified` | `is_unspecified` |

`UrlSafetyPolicy` raises `RuntimeError` for a category name outside this table.

An IPv6 address that embeds an IPv4 address is checked as itself and as the embedded address, and both must pass:

| Form | Recognized by | Embedded IPv4 address |
|---|---|---|
| IPv4-mapped | `ipv4_mapped` of the address object | The mapped address |
| NAT64 | A network of `URL_SAFETY_NAT64_NETWORKS` | The low 32 bits |
| IPv4-compatible | A network of `URL_SAFETY_IPV4_COMPAT_NETWORKS` | The low 32 bits |
| 6to4 | A network of `URL_SAFETY_SIX_TO_FOUR_NETWORKS` | The 32 bits after the first 16 |

## Where it runs

| Caller | URL checked | Result of a refusal |
|---|---|---|
| Search, `_safe_candidates` in `orchestrator/discovery_stage.py` | Each discovered URL, before selection | The URL is not a candidate for selection |
| Fetch, `_run_fetch` in `orchestrator/fetch_pipeline.py` | Each requested URL | Outcome `unsafe_target`, without a crawler request |
| Map and crawl, `orchestrator/site_pipeline.py` | The seed | Outcome `unsafe_seed`, without a crawler request |
| Map and crawl, `orchestrator/site_pipeline.py` | Each URL inside the crawl scope that a link, a sitemap or a search adds | The URL is recorded as `filtered` with the reason `unsafe_target` |
| Map and crawl, `orchestrator/site_pipeline.py` | Each `robots.txt` URL and each sitemap URL | The document is not requested |
| `_read_site_address` in `orchestrator/clients/crawl4ai_client.py`, for a search and a fetch | The [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses) of a page | The address is not requested, and the normal page is read |
| Every caller of the crawler | The final URL | [Final-URL check](final-url-check.md) |

Fetch, map, crawl and the Crawl4AI client call `crawl_url_safety`, which applies the operator's [domain lists](domain-lists.md) before the address rule. The client of the [browser backup](../search/browser-backup.md) calls the address rule alone. Search applies the domain lists during selection.

## Limits

- Asynchronous host lookups run on a dedicated `ThreadPoolExecutor` (`url-safety-dns`) of at most `MAX_URL_SAFETY_CONCURRENCY` (20) worker threads, separate from Python's default thread pool used by SQLite scheduling and other work. Permits are released only when the underlying resolver thread completes, so stalled lookups fail closed after `DNS_LOOKUP_TIMEOUT_S` without starving unrelated work. A search checks at most `CRAWL_CONCURRENCY` URLs at a time, and never more than 20. IP literals are checked directly on the event loop without acquiring a DNS worker.
- The check decides on the addresses that the resolver returns to the orchestrator. Crawl4AI makes the connection to the target and applies a rule of its own; [Deployment](../deployment/README.md) says what is known about it, and [Networks](networks.md) shows how it is configured.

## Decision

- [Check target addresses in the orchestrator as well as in Crawl4AI](../../adr/0500-check-addresses-in-the-orchestrator-and-in-crawl4ai.md)
- [Decide by resolved address and refuse a host when any address is blocked](../../adr/0501-decide-by-resolved-address.md)
- [Read the blocked categories and addresses from the environment](../../adr/0502-read-the-address-policy-from-the-environment.md)
- [Accept only `http` and `https` URLs](../../adr/0503-accept-only-http-and-https-urls.md)
- [Resolve hosts in worker threads](../../adr/0504-resolve-hosts-in-worker-threads.md)
- [DNS lookups have an explicit timeout on a dedicated worker pool](../../adr/0519-dns-lookups-have-an-explicit-timeout.md)
